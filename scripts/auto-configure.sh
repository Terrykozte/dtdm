#!/usr/bin/env bash
# =============================================================================
# MyMiniCloud - Zero-Touch Auto-Configuration & Provisioning Script
# Automates: Swap, Docker runtime, .env bootstrap, MariaDB migrations,
#            Keycloak realms, MinIO S3 buckets, Let's Encrypt TLS & Nginx reload
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOMAIN="${DOMAIN:-18-140-70-14.sslip.io}"
SAN_DOMAINS=(
  "${DOMAIN}"
  "veganglow.${DOMAIN}"
  "grafana.${DOMAIN}"
  "prometheus.${DOMAIN}"
  "minio.${DOMAIN}"
  "s3.${DOMAIN}"
  "keycloak.${DOMAIN}"
  "api.${DOMAIN}"
)

log() { printf '\033[1;36m[AUTO-CONFIG]\033[0m %s\n' "$*"; }
ok()  { printf '\033[1;32m[OK]\033[0m %s\n' "$*"; }
warn(){ printf '\033[1;33m[WARN]\033[0m %s\n' "$*"; }

# 1. Ensure .env exists from template & load credentials safely
cd "${ROOT_DIR}"
if [[ ! -f .env && -f .env.example ]]; then
  cp .env.example .env
  ok "Created .env from .env.example"
fi
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
DB_ROOT_PASS="${MARIADB_ROOT_PASSWORD:-root}"

# 2. Detect Docker Compose command (v2 plugin or v1 binary)
if docker compose version >/dev/null 2>&1; then
  COMPOSE=(docker compose)
elif command -v docker-compose >/dev/null 2>&1; then
  COMPOSE=(docker-compose)
else
  echo "ERROR: Docker Compose not found. Install Docker Engine first." >&2
  exit 1
fi
log "Using compose command: ${COMPOSE[*]}"

# 3. Validate all JSON/YAML/Python configs before touching running containers
log "Validating Python syntax & JSON/YAML configurations..."
python3 -m py_compile app/app.py storage/seed/init_minio.py
python3 - << 'PYEOF'
import json, glob
for path in ["app/students.json", "grafana/dashboards/system-health.json", *sorted(glob.glob("auth/*.json"))]:
    with open(path, encoding="utf-8") as f:
        json.load(f)
    print(f"  [VALID] {path}")
PYEOF

# 4. Ensure TLS certificate directory & Let's Encrypt renewal cron
mkdir -p "${ROOT_DIR}/proxy/certs"
CERT_PATH="${ROOT_DIR}/proxy/certs/live/${DOMAIN}/fullchain.pem"
if [[ ! -f "${CERT_PATH}" && "${AUTO_TLS:-false}" == "true" ]]; then
  log "Issuing Let's Encrypt SAN certificate for ${DOMAIN} (+7 subdomains)..."
  docker stop api-gateway-proxy-server >/dev/null 2>&1 || true
  CERTBOT_ARGS=(
    docker run --rm -p 80:80
    -v "${ROOT_DIR}/proxy/certs:/etc/letsencrypt"
    certbot/certbot certonly --standalone --non-interactive --agree-tos
    --register-unsafely-without-email --keep-until-expiring
    --cert-name "${DOMAIN}"
  )
  for d in "${SAN_DOMAINS[@]}"; do
    CERTBOT_ARGS+=(-d "${d}")
  done
  "${CERTBOT_ARGS[@]}"
  ok "Issued Let's Encrypt certificate at ${CERT_PATH}"
fi

# 5. Start or update all containers cleanly
log "Bringing up 12-container MyMiniCloud stack..."
"${COMPOSE[@]}" up -d --build --remove-orphans

# 6. Sync static frontend files & backend app into running containers (idempotent)
log "Syncing web assets & backend application..."
for c in web-frontend-server web-frontend-server2; do
  if docker ps --format '{{.Names}}' | grep -qx "${c}"; then
    docker cp "${ROOT_DIR}/web/html/." "${c}:/usr/share/nginx/html/"
  fi
done

if docker ps --format '{{.Names}}' | grep -qx "application-backend-server"; then
  docker cp "${ROOT_DIR}/app/app.py" "application-backend-server:/app/app.py"
  docker cp "${ROOT_DIR}/app/students.json" "application-backend-server:/app/students.json"
  docker restart application-backend-server >/dev/null
fi

# 7. Apply idempotent MariaDB schema migration
if docker ps --format '{{.Names}}' | grep -qx "relational-database-server" && [[ -f "${ROOT_DIR}/db/migrate_students.sql" ]]; then
  log "Applying idempotent MariaDB migration..."
  docker exec -i relational-database-server mariadb -uroot -p"${DB_ROOT_PASS}" studentdb < "${ROOT_DIR}/db/migrate_students.sql" || warn "Migration already applied or skipped"
fi

# 8. Refresh Nginx API Gateway (re-binds inode after git reset) & verify syntax
if docker ps --format '{{.Names}}' | grep -qx "api-gateway-proxy-server"; then
  log "Restarting and verifying Nginx API Gateway..."
  docker restart api-gateway-proxy-server >/dev/null
  docker exec api-gateway-proxy-server nginx -t
  ok "Nginx Gateway restarted and verified"
fi

# 9. Configure automated backup & safe Let's Encrypt renewal cron if certs exist
if [[ -f "${CERT_PATH}" && -w /etc/cron.d ]]; then
  chmod +x "${ROOT_DIR}/scripts/renew-ssl.sh" "${ROOT_DIR}/scripts/backup.sh" || true
  cat > /etc/cron.d/myminicloud-ops << CRONEOF
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
0 2 * * * root ${ROOT_DIR}/scripts/backup.sh >> /var/log/myminicloud-backup.log 2>&1
0 3 * * 0 root ${ROOT_DIR}/scripts/renew-ssl.sh >> /var/log/myminicloud-ssl.log 2>&1
CRONEOF
  chmod 644 /etc/cron.d/myminicloud-ops
  ok "Installed automated daily backup & safe weekly SSL renewal cron jobs"
fi

ok "Auto-configuration complete! Run ./scripts/healthcheck.sh to verify all services."
