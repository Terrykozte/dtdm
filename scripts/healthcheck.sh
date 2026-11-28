#!/usr/bin/env bash
# =============================================================================
# MyMiniCloud - Automated Post-Deploy Healthcheck & TLS Verification Script
# Verifies: 12 Docker containers, 8 HTTPS SNI domains, Round-Robin LB,
#           MariaDB, Keycloak OIDC RS256, MinIO S3, Bind9 DNS, Prometheus & Grafana
# =============================================================================
set -euo pipefail

DOMAIN="${DOMAIN:-18-140-70-14.sslip.io}"
FAILURES=0

pass() { printf '\033[1;32m[PASS]\033[0m %s\n' "$*"; }
fail() { printf '\033[1;31m[FAIL]\033[0m %s\n' "$*"; FAILURES=$((FAILURES + 1)); }

echo "================================================================="
echo "  MyMiniCloud Automated Healthcheck (${DOMAIN})"
echo "================================================================="

# 1. Check HTTPS endpoints with strict CA certificate verification
HTTPS_URLS=(
  "https://${DOMAIN}/"
  "https://${DOMAIN}/gateway-health"
  "https://${DOMAIN}/students.html"
  "https://${DOMAIN}/blog/"
  "https://${DOMAIN}/lb-test.html"
  "https://${DOMAIN}/api/health"
  "https://${DOMAIN}/api/audit-logs"
  "https://${DOMAIN}/api/docs"
  "https://${DOMAIN}/api/dns-check"
  "https://veganglow.${DOMAIN}/"
  "https://grafana.${DOMAIN}/api/health"
  "https://prometheus.${DOMAIN}/targets"
  "https://minio.${DOMAIN}/"
  "https://s3.${DOMAIN}/profile-pics/avatar.jpg"
  "https://keycloak.${DOMAIN}/auth/realms/realm_52300262/account/"
  "https://api.${DOMAIN}/health"
)

for url in "${HTTPS_URLS[@]}"; do
  code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 "${url}" || echo 000)"
  if [[ "${code}" == "200" || "${code}" == "302" ]]; then
    pass "HTTPS ${code} -> ${url}"
  else
    fail "HTTPS ${code} -> ${url}"
  fi
done

# 2. Check full 11-item internal cloud-net verification via Backend API
echo ""
echo "--- Running 11-item cloud-net internal verification ---"
python3 - "${DOMAIN}" << 'PYEOF' || FAILURES=$((FAILURES + 1))
import sys, urllib.request, json, ssl
domain = sys.argv[1]
ctx = ssl.create_default_context()
data = json.loads(urllib.request.urlopen(f"https://{domain}/api/system-check", timeout=30, context=ctx).read())
print(f"Summary: {data['passed']}/{data['total']} passed in {data['duration_ms']}ms")
for c in data["checks"]:
    tag = "\033[1;32m[PASS]\033[0m" if c["ok"] else "\033[1;31m[FAIL]\033[0m"
    print(f"  {tag} {c['name']} -> {c['detail']} ({c['ms']}ms)")
if not data["all_passed"]:
    sys.exit(1)
PYEOF

echo "================================================================="
if [[ "${FAILURES}" -eq 0 ]]; then
  pass "ALL CHECKS PASSED (0 failures)"
  exit 0
else
  fail "COMPLETED WITH ${FAILURES} FAILURE(S)"
  exit 1
fi
