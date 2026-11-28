#!/usr/bin/env bash
# =============================================================================
# MyMiniCloud - Safe Automated Let's Encrypt TLS Certificate Renewal Script
# Checks certificate expiration first (30-day threshold) to avoid unnecessary
# downtime. If renewal is due, stops Nginx briefly with a guaranteed EXIT trap,
# renews via standalone HTTP-01 challenge on port 80, and restores Nginx.
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -f "${ROOT_DIR}/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${ROOT_DIR}/.env"
  set +a
fi

DOMAIN="${DOMAIN:-18-140-70-14.sslip.io}"
CERT_PATH="${ROOT_DIR}/proxy/certs/live/${DOMAIN}/fullchain.pem"
RENEW_WINDOW_SECONDS="${RENEW_WINDOW_SECONDS:-2592000}" # 30 days
FORCE="${1:-}"

if [[ ! -f "${CERT_PATH}" ]]; then
  echo "[WARN] Certificate not found at ${CERT_PATH} — nothing to renew."
  exit 0
fi

if [[ "${FORCE}" != "--force" ]] && openssl x509 -checkend "${RENEW_WINDOW_SECONDS}" -noout -in "${CERT_PATH}" >/dev/null 2>&1; then
  EXPIRY="$(openssl x509 -enddate -noout -in "${CERT_PATH}" | cut -d= -f2)"
  echo "[OK] Certificate for ${DOMAIN} is valid until ${EXPIRY} (>30 days remaining) — skipping renewal (0s downtime)."
  exit 0
fi

echo "[RENEW] Certificate for ${DOMAIN} is within 30 days of expiry (or --force set). Renewing..."
NGINX_WAS_RUNNING=false
if docker ps --format '{{.Names}}' | grep -qx "api-gateway-proxy-server"; then
  NGINX_WAS_RUNNING=true
fi

restore_nginx() {
  if [[ "${NGINX_WAS_RUNNING}" == "true" ]]; then
    docker start api-gateway-proxy-server >/dev/null 2>&1 || true
    docker exec api-gateway-proxy-server nginx -t >/dev/null 2>&1 || true
  fi
}
trap restore_nginx EXIT

if [[ "${NGINX_WAS_RUNNING}" == "true" ]]; then
  docker stop api-gateway-proxy-server >/dev/null
fi

docker run --rm -p 80:80 \
  -v "${ROOT_DIR}/proxy/certs:/etc/letsencrypt" \
  certbot/certbot renew --quiet

echo "[OK] Let's Encrypt renewal completed for ${DOMAIN}."
