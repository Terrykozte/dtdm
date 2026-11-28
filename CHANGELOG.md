# Changelog

All notable changes to **MyMiniCloud** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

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
