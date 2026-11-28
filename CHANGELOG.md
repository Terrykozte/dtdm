# Changelog

All notable changes to **MyMiniCloud** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [2.2.0] - 2026-11-29

### Security & Production Hardening
- **Nginx OWASP Security Hardening (`proxy/nginx.conf`):** Fixed `add_header` inheritance so HSTS (`max-age=31536000; includeSubDomains`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, and `Permissions-Policy` are present on all HTTPS routes including `/`; enabled `server_tokens off`, gzip compression, and `limit_req_zone` rate limiting (`api_limit` & `auth_limit`).
- **Gunicorn Production WSGI & Non-Root Container (`app/Dockerfile`):** Replaced Flask dev server with multi-worker `gunicorn` running under non-root `appuser` with built-in container `HEALTHCHECK`.
- **RBAC Write-Guard & Compliance Audit Trail (`app/app.py`, `db/`):** Added `REQUIRE_AUTH_FOR_WRITE` flag enforcing Keycloak RS256 Bearer JWT on all mutating CRUD routes in production, strict `CORS_ALLOWED_ORIGINS` whitelist, least-privilege DML `appuser` support with `db/init/003_sync_appuser.sh`, and persistent `studentdb.audit_logs` (`GET /audit-logs`). Fixed regex escape `DeprecationWarning` for zero-warning test runs.
- **Container Healthchecks & Alerting (`docker-compose.yml`, `monitor/alerts.yml`):** Added healthchecks across core services and 5 live Prometheus alerting rules (`ServiceTargetDown`, `HighCpuUsage`, `HighMemoryUsage`, `LowDiskSpace`, `WebClusterDegraded`).
- **1-Click Customer Installer & Safe SSL Renewal (`scripts/install.sh`, `scripts/renew-ssl.sh`):** Interactive commercial deployment script generating 24-char cryptographic credentials (`chmod 600 .env`), custom-domain Nginx setup, Let's Encrypt TLS issuance, `.env`-aware `chmod 600` backups, and expiry-checked SSL auto-renewal with guaranteed Nginx recovery trap.
- **Expanded Tests & YAML Issue Forms:** 31 passing `pytest` tests (`-W error::DeprecationWarning`), 27-point healthcheck (`16 HTTPS + 11 internal`), and modern GitHub `.yml` Issue Forms.

## [2.1.0] - 2026-11-29

### Added
- **Automated Test Suite (`tests/test_app.py`):** 22 `pytest` unit and API integration tests covering payload validation, parameterized SQL safety, OIDC `401` protection, RFC 1035 DNS name decoding, CSV UTF-8 BOM export, and Swagger/OpenAPI endpoints.
- **OpenAPI 3.0.3 & Swagger UI (`/api/docs` & `docs/openapi.yaml`):** Interactive REST API documentation served live behind HTTPS.
- **Disaster Recovery (`scripts/backup.sh` & `scripts/restore.sh`):** Compressed MariaDB + MinIO + Keycloak backups with SHA256 checksums, 14-day retention, optional AWS S3 off-site sync, and 1-command restore.
- **Hardened Production Compose (`docker-compose.prod.yml`):** Closes internal ports from public internet, enforces `.env` credentials, and adds memory caps & JSON log rotation.
- **Commercial Architecture & Roadmap (`docs/ARCHITECTURE.md`, `ROADMAP.md`):** OIDC sequence diagram, self-hosted vs. managed cloud ROI cost table (~90% savings), and multi-stage roadmap.
- **100% Community Health & Visual Showcase:** Added `CODE_OF_CONDUCT.md`, `.github/ISSUE_TEMPLATE/config.yml`, `1280x640` Social Preview banner, and live HTTPS production screenshots.

## [2.0.0] - 2026-11-29

### Added
- **HTTPS TLS 1.3 Termination (Let's Encrypt CA):** Full SSL/TLS termination on Nginx API Gateway port `443` with HTTP/2, HSTS, automatic HTTP `301` redirection, and 8 SNI virtual hosts (`18-140-70-14.sslip.io`, `veganglow`, `api`, `keycloak`, `minio`, `s3`, `prometheus`, `grafana`).
- **Full-Stack Student Management System (`/students.html` & `/api/students-db`):** Complete MariaDB 11 CRUD, search, multi-facet filtering, sorting, pagination, KPI summary cards, major distribution analytics, JSON bulk import, UTF-8 Excel CSV export, and Dark/Light theme toggle.
- **Interactive Backend Control Panel (`/api/`):** 5-tab browser console featuring REST API Explorer, Keycloak OIDC RS256 JWT verifier (`401` → `200`), MariaDB viewer, Bind9 UDP DNS lookup (`*.cloud.local`), and 11-check automated system health verifier.
- **1-Click Prometheus Graph Routes (`/prom-one` & `/prom-graph`):** Pre-configured PromQL multi-metric and multi-panel live graphs accessible directly from the gateway.
- **Load Balancer Upstream Telemetry:** Live `X-Upstream` container IP column on `/lb-test.html`.
- **DevOps & Open-Source Tooling:** `Makefile` validation/lifecycle commands, `.env.example`, `.editorconfig`, `LICENSE` (MIT), `SECURITY.md`, `CONTRIBUTING.md`, and GitHub issue/PR templates.

### Changed
- Decoupled Student Management into its dedicated `/students.html` view for a cleaner main portal homepage.
- Upgraded Student Management action buttons with semantic color-coding and two-tier glass toolbar layout.
- Updated `proxy/nginx.conf` with dedicated `web_whoami` upstream to guarantee deterministic 50/50 Round-Robin switching on browser refresh.

## [1.0.0] - 2026-11-13

### Added
- Initial 9-server MyMiniCloud architecture across 12 Docker containers on `cloud-net` (`10.10.10.0/24`).
- Keycloak 26 realms (`realm_52300262`, `realm_sv001`) with OIDC client `flask-app` and student users (`sv01`, `sv02`).
- Automated MinIO S3 bucket initialization (`demo`, `profile-pics`, `documents`) via `init_minio.py`.
- ISC Bind9 internal DNS zone `cloud.local`, Prometheus 5-target scraping, and provisioned Grafana dashboard `System Health of 52300262`.
- Containerized VeganGlow Next.js 16 storefront integration (`terrykozte/veganglow:latest`) and live deployment on AWS EC2 Singapore.
