#!/usr/bin/env bash
# =============================================================================
# MyMiniCloud - Automated Backup & Disaster Recovery Script
# Backs up MariaDB (studentdb + minicloud), Keycloak realms, MinIO S3 data,
# and Nginx/DNS configs into timestamped .tar.gz archives with retention policy.
# Optional: set S3_BACKUP_BUCKET=s3://your-bucket/backups to sync off-site.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${ROOT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.env"
  set +a
fi

BACKUP_DIR="${BACKUP_DIR:-${ROOT_DIR}/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
STAGE_DIR="${BACKUP_DIR}/myminicloud-${STAMP}"
ARCHIVE="${BACKUP_DIR}/myminicloud-${STAMP}.tar.gz"
DB_ROOT_PASS="${MARIADB_ROOT_PASSWORD:-root}"

mkdir -p "${STAGE_DIR}"
echo "[BACKUP] Starting MyMiniCloud backup at ${STAMP}..."

# 1. MariaDB logical SQL dump (consistent InnoDB snapshot)
if docker ps --format '{{.Names}}' | grep -qx "relational-database-server"; then
  docker exec relational-database-server \
    mariadb-dump -uroot -p"${DB_ROOT_PASS}" --single-transaction --routines --triggers \
    --databases studentdb minicloud > "${STAGE_DIR}/mariadb-all.sql"
  echo "[OK] MariaDB dump saved ($(du -h "${STAGE_DIR}/mariadb-all.sql" | cut -f1))"
fi

# 2. Infrastructure configs & Keycloak realm exports
cp -r "${ROOT_DIR}/auth" "${STAGE_DIR}/auth"
cp -r "${ROOT_DIR}/dns" "${STAGE_DIR}/dns"
cp -r "${ROOT_DIR}/grafana" "${STAGE_DIR}/grafana"
cp -r "${ROOT_DIR}/monitor" "${STAGE_DIR}/monitor"
cp "${ROOT_DIR}/proxy/nginx.conf" "${STAGE_DIR}/nginx.conf"

# 3. MinIO S3 object storage data
if [[ -d "${ROOT_DIR}/storage/data" ]]; then
  tar -czf "${STAGE_DIR}/minio-data.tar.gz" -C "${ROOT_DIR}/storage" data
  echo "[OK] MinIO S3 data archived"
fi

# 4. Package compressed archive + SHA256 checksum (restrict archive permissions)
tar -czf "${ARCHIVE}" -C "${BACKUP_DIR}" "myminicloud-${STAMP}"
chmod 600 "${ARCHIVE}"
sha256sum "${ARCHIVE}" > "${ARCHIVE}.sha256"
chmod 644 "${ARCHIVE}.sha256"
rm -rf "${STAGE_DIR}"
echo "[OK] Archive created: ${ARCHIVE} ($(du -h "${ARCHIVE}" | cut -f1), mode 600)"

# 5. Optional off-site sync to AWS S3
if [[ -n "${S3_BACKUP_BUCKET:-}" ]] && command -v aws >/dev/null 2>&1; then
  aws s3 cp "${ARCHIVE}" "${S3_BACKUP_BUCKET}/"
  aws s3 cp "${ARCHIVE}.sha256" "${S3_BACKUP_BUCKET}/"
  echo "[OK] Synced backup off-site to ${S3_BACKUP_BUCKET}"
fi

# 6. Prune local backups older than RETENTION_DAYS
find "${BACKUP_DIR}" -name "myminicloud-*.tar.gz*" -mtime +"${RETENTION_DAYS}" -delete
echo "[DONE] Retention policy applied (${RETENTION_DAYS} days)."
