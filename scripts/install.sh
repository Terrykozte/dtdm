#!/usr/bin/env bash
# =============================================================================
# MyMiniCloud - 1-Click Commercial / Production Customer Installer
# Automates: Strong random credential generation, .env hardening (chmod 600),
#            custom domain TLS Let's Encrypt issuance, hardened compose launch,
#            nightly backup cron & monthly SSL renewal cron.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${ROOT_DIR}"

if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
  echo "Please run as root (sudo ./scripts/install.sh)" >&2
  exit 1
fi

gen_secret() {
  openssl rand -base64 24 | tr -dc 'A-Za-z0-9' | head -c 24
}

echo "================================================================="
echo "  MyMiniCloud Production Installer (v2.2.0)"
echo "================================================================="

read -r -p "Primary Domain (e.g. cloud.example.com or 18-140-70-14.sslip.io): " DOMAIN
read -r -p "Admin Email for Let's Encrypt SSL notifications: " ACME_EMAIL

if [[ -z "${DOMAIN}" ]]; then
  echo "ERROR: Domain cannot be empty." >&2
  exit 1
fi

# Verify Docker Compose v2 (required by docker-compose.prod.yml !reset directives)
if ! docker compose version >/dev/null 2>&1; then
  echo "ERROR: Docker Compose v2 ('docker compose') is required for production mode." >&2
  echo "Install via: sudo apt-get update && sudo apt-get install -y docker-compose-plugin" >&2
  exit 1
fi

chmod +x "${ROOT_DIR}"/scripts/*.sh "${ROOT_DIR}"/db/init/*.sh 2>/dev/null || true

# 1. Generate cryptographically strong secrets into .env (chmod 600)
if [[ ! -f .env ]]; then
  DB_ROOT_PASS="$(gen_secret)"
  DB_APP_PASS="$(gen_secret)"
  KC_ADMIN_PASS="$(gen_secret)"
  MINIO_PASS="$(gen_secret)"
  GRAFANA_PASS="$(gen_secret)"

  cat > .env << ENVEOF
DOMAIN=${DOMAIN}
DOCKERHUB_USER=terrykozte
REQUIRE_AUTH_FOR_WRITE=true
CORS_ALLOWED_ORIGINS=https://${DOMAIN},https://api.${DOMAIN},https://veganglow.${DOMAIN}

MARIADB_ROOT_PASSWORD=${DB_ROOT_PASS}
DB_HOST=relational-database-server
DB_PORT=3306
DB_USER=appuser
DB_PASSWORD=${DB_APP_PASS}
DB_NAME=studentdb

OIDC_ISSUER=http://authentication-identity-server:8080/auth/realms/realm_52300262
OIDC_REALM=realm_52300262
OIDC_AUDIENCE=flask-app
KC_BOOTSTRAP_ADMIN_USERNAME=admin
KC_BOOTSTRAP_ADMIN_PASSWORD=${KC_ADMIN_PASS}

MINIO_ROOT_USER=minioadmin
MINIO_ROOT_PASSWORD=${MINIO_PASS}

GF_SECURITY_ADMIN_USER=admin
GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASS}
ENVEOF
  chmod 600 .env
  echo "[OK] Generated hardened .env with 24-char random credentials (chmod 600)"
else
  echo "[INFO] Existing .env found — preserving current credentials"
fi

# 1b. Update Nginx virtual host domain if installing on a custom domain
if [[ "${DOMAIN}" != "18-140-70-14.sslip.io" ]] && grep -q "18-140-70-14.sslip.io" "${ROOT_DIR}/proxy/nginx.conf"; then
  cp "${ROOT_DIR}/proxy/nginx.conf" "${ROOT_DIR}/proxy/nginx.conf.bak"
  sed -i "s|18-140-70-14\.sslip\.io|${DOMAIN}|g" "${ROOT_DIR}/proxy/nginx.conf"
  echo "[OK] Configured proxy/nginx.conf for custom domain: ${DOMAIN} (backup: proxy/nginx.conf.bak)"
fi

# 2. Issue Let's Encrypt SAN certificate for all 8 service subdomains
mkdir -p "${ROOT_DIR}/proxy/certs"
if [[ ! -f "${ROOT_DIR}/proxy/certs/live/${DOMAIN}/fullchain.pem" ]]; then
  docker stop api-gateway-proxy-server >/dev/null 2>&1 || true
  EMAIL_FLAG="--register-unsafely-without-email"
  [[ -n "${ACME_EMAIL}" ]] && EMAIL_FLAG="--email ${ACME_EMAIL}"
  # shellcheck disable=SC2086
  docker run --rm -p 80:80 \
    -v "${ROOT_DIR}/proxy/certs:/etc/letsencrypt" \
    certbot/certbot certonly --standalone --non-interactive --agree-tos ${EMAIL_FLAG} \
    --cert-name "${DOMAIN}" \
    -d "${DOMAIN}" -d "veganglow.${DOMAIN}" -d "grafana.${DOMAIN}" \
    -d "prometheus.${DOMAIN}" -d "minio.${DOMAIN}" -d "s3.${DOMAIN}" \
    -d "keycloak.${DOMAIN}" -d "api.${DOMAIN}"
  echo "[OK] Issued Let's Encrypt TLS certificate for ${DOMAIN} (+7 subdomains)"
fi

# 3. Launch hardened production stack (ports 80 & 443 only)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

# 4. Install automated daily backup (02:00 UTC) & safe weekly SSL renewal (Sun 03:00 UTC)
cat > /etc/cron.d/myminicloud-ops << CRONEOF
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin
0 2 * * * root ${ROOT_DIR}/scripts/backup.sh >> /var/log/myminicloud-backup.log 2>&1
0 3 * * 0 root ${ROOT_DIR}/scripts/renew-ssl.sh >> /var/log/myminicloud-ssl.log 2>&1
CRONEOF
chmod 644 /etc/cron.d/myminicloud-ops
echo "[OK] Installed nightly backup & safe weekly SSL auto-renewal cron jobs"

# 5. Post-install health verification
DOMAIN="${DOMAIN}" "${ROOT_DIR}/scripts/healthcheck.sh"
echo "================================================================="
echo "  Deployment Ready: https://${DOMAIN}/"
echo "  Credentials stored securely in: ${ROOT_DIR}/.env (chmod 600)"
echo "================================================================="
