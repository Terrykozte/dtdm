# Security Policy

## Security Architecture

MyMiniCloud enforces defense-in-depth practices across the containerized stack:

1. **Transport Security & OWASP Headers (TLS 1.3):** External traffic is terminated at `api-gateway-proxy-server` using Let's Encrypt certificates (`TLSv1.2` / `TLSv1.3`), HTTP/2, automatic `301` HTTPS redirection, `server_tokens off`, `limit_req_zone` rate limiting (`api_limit` & `auth_limit`), and 5 OWASP response headers (`Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`).
2. **Non-Root Runtime & Container Health:** The application backend runs multi-worker `gunicorn` under an unprivileged non-root `appuser` account with built-in container healthchecks across core services.
3. **Authentication, RBAC Write-Guard & Compliance Audit Trail:** Protected endpoints verify asymmetric `RS256` JWT signatures against Keycloak's JWKS endpoint (`/protocol/openid-connect/certs`). In production (`docker-compose.prod.yml`), `REQUIRE_AUTH_FOR_WRITE=true` enforces Bearer JWT authentication on all mutating routes, `CORS_ALLOWED_ORIGINS` restricts cross-origin access, and all CRUD mutations are recorded in `studentdb.audit_logs` (`GET /api/audit-logs`).
4. **Network Segmentation & Least-Privilege DB:** All 12 containers communicate on a private Docker bridge subnet (`cloud-net: 10.10.10.0/24`). Production mode closes all internal ports (only `80` and `443` exposed). Database user `appuser` is restricted strictly to DML (`SELECT, INSERT, UPDATE, DELETE` — no `CREATE`/`ALTER`/`DROP`).
5. **Secret Hygiene & Encrypted-at-Rest Permissions:** Private keys (`*.pem`, `*.key`), environment files (`.env`, `keys-backup.*`), backup archives (`backups/`), and TLS directories (`proxy/certs/`) are strictly excluded via `.gitignore`. Commercial installations (`scripts/install.sh`) generate 24-char random credentials with `chmod 600 .env` and store backup archives with `chmod 600` + SHA256 verification.

## Reporting a Vulnerability

If you discover a security issue in this repository, please open a private security advisory on GitHub or contact the maintainer directly rather than posting exploit details publicly.
