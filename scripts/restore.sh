#!/usr/bin/env bash
# =============================================================================
# MyMiniCloud - One-Command Disaster Recovery Restore Script
# Usage: ./scripts/restore.sh backups/myminicloud-YYYYMMDDTHHMMSSZ.tar.gz
# =============================================================================
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path-to-backup.tar.gz>" >&2
  exit 1
fi

ARCHIVE="$1"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${ROOT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.env"
  set +a
fi
DB_ROOT_PASS="${MARIADB_ROOT_PASSWORD:-root}"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "${TMP_DIR}"' EXIT

if [[ ! -f "${ARCHIVE}" ]]; then
  echo "ERROR: Backup archive not found: ${ARCHIVE}" >&2
  exit 1
fi

if [[ -f "${ARCHIVE}.sha256" ]]; then
  echo "[RESTORE] Verifying SHA256 integrity checksum..."
  sha256sum -c "${ARCHIVE}.sha256"
fi

tar -xzf "${ARCHIVE}" -C "${TMP_DIR}"
EXTRACTED="$(find "${TMP_DIR}" -mindepth 1 -maxdepth 1 -type d | head -n 1)"

# 1. Restore MariaDB databases
if [[ -f "${EXTRACTED}/mariadb-all.sql" ]]; then
  echo "[RESTORE] Restoring MariaDB (studentdb + minicloud)..."
  docker exec -i relational-database-server mariadb -uroot -p"${DB_ROOT_PASS}" < "${EXTRACTED}/mariadb-all.sql"
  echo "[OK] MariaDB restored"
fi

# 2. Restore MinIO S3 object storage data
if [[ -f "${EXTRACTED}/minio-data.tar.gz" ]]; then
  echo "[RESTORE] Restoring MinIO S3 object storage..."
  tar -xzf "${EXTRACTED}/minio-data.tar.gz" -C "${ROOT_DIR}/storage"
  docker restart object-storage-server >/dev/null || true
  echo "[OK] MinIO S3 restored"
fi

echo "[DONE] Disaster recovery restore completed. Run ./scripts/healthcheck.sh to verify."
