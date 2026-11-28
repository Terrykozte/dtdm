<div align="center">

<img src="docs/assets/social-preview.jpg" alt="MyMiniCloud — 9-Server Cloud Infrastructure Stack" width="100%" />

# ☁️ MyMiniCloud — Self-Hosted 9-Server Cloud Infrastructure Stack

**Production-grade, self-hosted private cloud platform orchestrating 9 core cloud server layers (12 Docker containers) behind Let's Encrypt HTTPS TLS 1.3, Round-Robin Load Balancing, MariaDB 11 Student CRUD, Keycloak 26 OIDC SSO, MinIO S3, Bind9 Internal DNS, Prometheus, Grafana, OpenAPI Swagger & VeganGlow Next.js 16 — deployed live on AWS EC2 at ~90% lower cost than equivalent managed cloud services.**

[![Production Status](https://img.shields.io/badge/Status-Live%20Production-10b981?style=flat&logo=statuspage&logoColor=white)](https://18-140-70-14.sslip.io/api/#verify)
[![Tests](https://img.shields.io/badge/Tests-31%20Pytest%20Passing-22c55e?style=flat&logo=pytest&logoColor=white)](tests/test_app.py)
[![Security](https://img.shields.io/badge/Security-OWASP%20Headers%20%2B%20Gunicorn%20Non--Root-0284c7?style=flat&logo=owasp&logoColor=white)](SECURITY.md)
[![OpenAPI 3.0](https://img.shields.io/badge/OpenAPI-3.0.3%20Swagger-85EA2D?style=flat&logo=swagger&logoColor=black)](https://18-140-70-14.sslip.io/api/docs)
[![HTTPS TLS 1.3](https://img.shields.io/badge/HTTPS-Let's%20Encrypt%20TLS%201.3-059669?logo=letsencrypt&logoColor=white)](https://18-140-70-14.sslip.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

![AWS EC2](https://img.shields.io/badge/AWS-EC2%20Singapore-FF9900?style=flat-square&logo=amazonwebservices&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-12%20Containers-2496ED?style=flat-square&logo=docker&logoColor=white)
![Nginx](https://img.shields.io/badge/Nginx-TLS%201.3%20%26%20LB-009639?style=flat-square&logo=nginx&logoColor=white)
![Flask](https://img.shields.io/badge/Python%203.11-Flask%20REST%20API-000000?style=flat-square&logo=flask&logoColor=white)
![MariaDB](https://img.shields.io/badge/MariaDB-11-003545?style=flat-square&logo=mariadb&logoColor=white)
![Keycloak](https://img.shields.io/badge/Keycloak-26%20OIDC-4D4D4D?style=flat-square&logo=keycloak&logoColor=white)
![MinIO](https://img.shields.io/badge/MinIO-S3%20Storage-C72E49?style=flat-square&logo=minio&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-Monitoring-E6522C?style=flat-square&logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-Dashboards-F46800?style=flat-square&logo=grafana&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16%20VeganGlow-000000?style=flat-square&logo=nextdotjs&logoColor=white)

[🌐 Live HTTPS Portal](https://18-140-70-14.sslip.io/) · [🎓 Student CRUD](https://18-140-70-14.sslip.io/students.html) · [📘 Swagger API Docs](https://18-140-70-14.sslip.io/api/docs) · [📊 Grafana](https://grafana.18-140-70-14.sslip.io/d/system-health-52300262/system-health-of-52300262) · [🌿 VeganGlow](https://veganglow.18-140-70-14.sslip.io/) · [🏗️ Architecture & ROI](docs/ARCHITECTURE.md) · [🗺️ Roadmap](ROADMAP.md)

</div>

---

## 📸 Live Production Showcase

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://18-140-70-14.sslip.io/">
        <img src="docs/screenshots/01-portal-https.png" alt="MyMiniCloud HTTPS Portal" />
      </a>
      <br /><strong>🌐 MyMiniCloud Unified HTTPS Portal (TLS 1.3)</strong>
    </td>
    <td align="center" width="50%">
      <a href="https://18-140-70-14.sslip.io/students.html">
        <img src="docs/screenshots/02-student-crud.png" alt="Student Management CRUD UI" />
      </a>
      <br /><strong>🎓 Full-Stack Student Management (MariaDB 11 CRUD)</strong>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <a href="https://18-140-70-14.sslip.io/api/">
        <img src="docs/screenshots/03-backend-console.png" alt="Backend 5-Tab Control Console" />
      </a>
      <br /><strong>⚙️ 5-Tab Backend Console (REST · OIDC JWT · DNS · Verify)</strong>
    </td>
    <td align="center" width="50%">
      <a href="https://veganglow.18-140-70-14.sslip.io/">
        <img src="docs/screenshots/04-veganglow-store.png" alt="VeganGlow Next.js 16 Storefront" />
      </a>
      <br /><strong>🌿 VeganGlow E-Commerce Storefront (Next.js 16)</strong>
    </td>
  </tr>
</table>

---

## 💼 Why MyMiniCloud? (Business Value & Cost Optimization)

Startups, SMEs, and university engineering labs frequently spend **\$200–\$260/month** provisioning separate managed cloud services (ALB + RDS + Auth0/Cognito + Managed Prometheus/Grafana + Fargate). **MyMiniCloud** packages all **9 core cloud layers** into a single reproducible, hardened Docker stack with **zero vendor lock-in**:

| Metric | Managed Multi-Service Cloud | MyMiniCloud Self-Hosted (AWS EC2) |
| :--- | :--- | :--- |
| **Estimated Monthly Cost** | ~\$236 / month | **~\$18–\$25 / month (~90% cost savings)** |
| **Provisioning Time** | Hours of IAM / VPC / Console clicks | **< 2 minutes** via `make auto-config` |
| **TLS Security & SNI** | Separate ALB/ACM per service | **Let's Encrypt SAN TLS 1.3** across 8 subdomains |
| **Disaster Recovery** | Vendor-specific snapshots | Automated `scripts/backup.sh` + SHA256 + 1-command `restore.sh` |
| **Portability** | Locked to a single cloud vendor | Runs identically on AWS, GCP, DigitalOcean, Hetzner, or On-Premise |

> 📖 Read the full cost breakdown, network hardening model, and OIDC sequence diagram in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

---

## 🏗️ System Architecture

```mermaid
flowchart TB
    User["👤 Internet Client (Browser / API)"] -->|HTTPS :443 TLS 1.3 + HTTP/2| GW["🛡️ Nginx API Gateway & LB<br/>api-gateway-proxy-server<br/>10.10.10.80 · 8 SNI Hosts"]

    subgraph CloudNet["🐳 Docker Bridge Network: cloud-net (10.10.10.0/24)"]
        direction TB
        GW -->|Round-Robin /| Web1["🌐 Web Frontend 1<br/>10.10.10.10 :80"]
        GW -->|Round-Robin /| Web2["🌐 Web Frontend 2<br/>10.10.10.11 :80"]
        GW -->|veganglow.*| VG["🌿 VeganGlow Next.js 16<br/>10.10.10.12 :3000"]
        GW -->|/api/ & api.*| App["⚙️ Flask App Backend<br/>10.10.10.20 :8081"]
        GW -->|keycloak.* & /auth/| KC["🔐 Keycloak 26 OIDC<br/>10.10.10.40 :8080"]
        GW -->|minio.* & s3.*| MinIO["🪣 MinIO Object Storage S3<br/>10.10.10.50 :9000/:9001"]
        GW -->|prometheus.*| Prom["📈 Prometheus TSDB<br/>10.10.10.60 :9090"]
        GW -->|grafana.*| Graf["📊 Grafana Dashboard<br/>10.10.10.70 :3000"]

        App -->|SQL :3306| DB["🗄️ MariaDB 11<br/>10.10.10.30 :3306"]
        App -->|JWKS RS256| KC
        App -->|UDP :53 *.cloud.local| DNS["🧭 Bind9 Internal DNS<br/>10.10.10.53 :53"]

        Prom -->|Scrape :9100| NodeExp["📡 Node Exporter<br/>10.10.10.61 :9100"]
        Prom -->|Scrape /metrics| Web1
        Prom -->|Scrape /metrics| Web2
        Prom -->|Scrape S3 Metrics| MinIO
        Graf -->|PromQL| Prom
    end
```

---

## 🌐 Live Production Endpoints (AWS EC2 — HTTPS)

All endpoints run behind trusted **Let's Encrypt TLS 1.3** certificates on `18.140.70.14`:

| Service | Production HTTPS URL | Highlights |
| :--- | :--- | :--- |
| **MyMiniCloud Portal** | [https://18-140-70-14.sslip.io/](https://18-140-70-14.sslip.io/) | Unified service portal, live status bar, auto `301` HTTPS redirect |
| **Student Management (CRUD)** | [https://18-140-70-14.sslip.io/students.html](https://18-140-70-14.sslip.io/students.html) | Full CRUD on MariaDB 11, KPI cards, Dark/Light theme, JSON & CSV export |
| **Swagger OpenAPI 3.0 Docs** | [https://18-140-70-14.sslip.io/api/docs](https://18-140-70-14.sslip.io/api/docs) | Interactive Swagger UI + downloadable [openapi.yaml](docs/openapi.yaml) |
| **Backend Console (5 Tabs)** | [https://18-140-70-14.sslip.io/api/](https://18-140-70-14.sslip.io/api/) | REST Playground, OIDC JWT Tester, MariaDB Viewer, Bind9 DNS GUI, System Verifier |
| **Load Balancer Test** | [https://18-140-70-14.sslip.io/lb-test.html](https://18-140-70-14.sslip.io/lb-test.html) | 10-request Round-Robin visualizer with `X-Upstream` container IP telemetry |
| **Technical Blog (3 Posts)** | [https://18-140-70-14.sslip.io/blog/](https://18-140-70-14.sslip.io/blog/) | Static Nginx blog with custom SVG illustrations |
| **Keycloak Admin & SSO** | [https://keycloak.18-140-70-14.sslip.io/auth/admin/](https://keycloak.18-140-70-14.sslip.io/auth/admin/) | Realms `realm_52300262` & `realm_sv001`, OIDC client `flask-app` |
| **MinIO S3 Console** | [https://minio.18-140-70-14.sslip.io/](https://minio.18-140-70-14.sslip.io/) | S3 buckets `demo`, `profile-pics`, `documents` + HTTPS public assets (`s3.*`) |
| **Prometheus 1-Click Graphs** | [https://18-140-70-14.sslip.io/prom-graph](https://18-140-70-14.sslip.io/prom-graph) | Pre-loaded 5-panel live PromQL dashboard & [5/5 UP Targets](https://prometheus.18-140-70-14.sslip.io/targets) |
| **Grafana Dashboard** | [https://grafana.18-140-70-14.sslip.io/d/system-health-52300262/system-health-of-52300262](https://grafana.18-140-70-14.sslip.io/d/system-health-52300262/system-health-of-52300262) | Real-time CPU, RAM, Network RX/TX, Load Average & Target status |
| **VeganGlow Storefront** | [https://veganglow.18-140-70-14.sslip.io/](https://veganglow.18-140-70-14.sslip.io/) | Containerized Next.js 16 e-commerce storefront |

---

## 🖥️ 9 Core Cloud Server Layers (12 Containers)

| # | Server Layer | Container Name | Internal IP | Internal / Host Port | Stack |
| :-: | :--- | :--- | :---: | :---: | :--- |
| **1** | **Web Frontend** | `web-frontend-server` | `10.10.10.10` | `80` / `8080` | Nginx Alpine (Portal, Blog, Student SPA) |
| **1b** | *Web Replica (LB)* | `web-frontend-server2` | `10.10.10.11` | `80` / `8082` | Nginx Alpine (Round-Robin peer) |
| **1c** | *E-Commerce App* | `veganglow-web` | `10.10.10.12` | `3000` / `3001` | Next.js 16 (`terrykozte/veganglow:latest`) |
| **2** | **Application Backend** | `application-backend-server` | `10.10.10.20` | `8081` / `8085` | Python 3.11 + Gunicorn WSGI (Non-Root) + Flask + PyMySQL + python-jose |
| **3** | **Relational Database** | `relational-database-server` | `10.10.10.30` | `3306` / `3306` | MariaDB 11 (`studentdb`, `minicloud`) |
| **4** | **Identity / Auth (IAM)** | `authentication-identity-server` | `10.10.10.40` | `8080` / `8081` | Keycloak 26 (OIDC, RS256 JWT) |
| **5** | **Object Storage (S3)** | `object-storage-server` | `10.10.10.50` | `9000,9001` | MinIO S3 API & Web Console |
| **6** | **Internal DNS** | `internal-dns-server` | `10.10.10.53` | `53` / `1053` | ISC Bind9 9.18 (`*.cloud.local`) |
| **7** | **Monitoring (TSDB)** | `monitoring-prometheus-server` | `10.10.10.60` | `9090` / `9090` | Prometheus + PromQL |
| **7b** | *Host Exporter* | `monitoring-node-exporter-server` | `10.10.10.61` | `9100` / `9100` | Prometheus Node Exporter |
| **8** | **Visualization** | `monitoring-grafana-dashboard-server` | `10.10.10.70` | `3000` / `3000` | Grafana OSS (Auto-provisioned) |
| **9** | **API Gateway / LB** | `api-gateway-proxy-server` | `10.10.10.80` | `80,443` | Nginx Stable (TLS 1.3, 8 SNI hosts, LB) |

---

## 🔄 CI/CD, Testing & Disaster Recovery

```mermaid
flowchart LR
    Push["🔀 GitFlow Push / PR<br/>(develop → main)"] --> Test["🧪 1. Lint & Pytest<br/>31 Tests (0 Warnings) · JSON · YAML"]
    Test --> Build["🐳 2. Docker Buildx<br/>Build & Non-Root Smoke-Test"]
    Build --> Hub["📦 3. Docker Hub<br/>Publish :latest & :sha"]
    Hub --> Deploy["☁️ 4. AWS EC2 Deploy<br/>scripts/auto-configure.sh"]
    Deploy --> Verify["✅ 5. Healthcheck<br/>16 HTTPS + 11 Internal Checks"]
```

### Operational Commands (`Makefile` & 1-Click Installer)
```bash
# 1-Click Commercial / Production Installer (generates 24-char secrets, TLS, cron)
sudo ./scripts/install.sh

# Development mode (exposes service ports locally)
cp .env.example .env
make up

# Production hardened mode (closes internal ports, enforces JWT writes & resource caps)
make up-prod

# Run automated unit & API tests (pytest — strict zero-warning mode)
pip install -r app/requirements.txt -r requirements-dev.txt
make test

# Zero-touch server auto-configuration (DB migration, TLS renewal cron, Nginx verification)
make auto-config

# Run full 16-endpoint HTTPS + 11-service internal healthcheck (27 checks)
make healthcheck

# Create compressed SHA256-verified backup (MariaDB + MinIO + Keycloak + configs, chmod 600)
make backup
# Restore from backup archive:
./scripts/restore.sh backups/myminicloud-YYYYMMDDTHHMMSSZ.tar.gz
```

---

## 📁 Repository Structure

```text
.
├── .github/
│   ├── ISSUE_TEMPLATE/             # Bug report, feature request & discussion redirect config
│   └── PULL_REQUEST_TEMPLATE.md    # Standard PR review checklist
├── app/                            # Flask REST API, Swagger UI, OIDC verifier & Bind9 UDP client
├── auth/                           # Keycloak 26 realm exports (realm_52300262, realm_sv001)
├── ci/
│   └── ci-cd.yml                   # 4-stage GitHub Actions CI/CD pipeline
├── db/                             # MariaDB init scripts, schema migration & CRUD SQL demo
├── dns/                            # Bind9 configuration & authoritative zone db.cloud.local
├── docs/
│   ├── ARCHITECTURE.md             # Deep-dive network/OIDC architecture & Cloud ROI cost analysis
│   ├── openapi.yaml                # OpenAPI 3.0.3 REST API specification
│   ├── assets/social-preview.jpg   # 1280x640 GitHub Social Preview banner
│   └── screenshots/                # Live production HTTPS screenshots
├── grafana/                        # Provisioned Prometheus datasource & system-health dashboard
├── monitor/                        # Prometheus scrape config & 5 alerting rules (alerts.yml)
├── proxy/                          # Hardened OWASP Nginx TLS 1.3 Gateway, 8 SNI hosts & LB
├── scripts/
│   ├── install.sh                  # 1-Click Commercial Installer (random secrets, TLS, prod stack)
│   ├── auto-configure.sh           # Zero-touch EC2 provisioning, DB migration & Nginx reload
│   ├── healthcheck.sh              # Post-deploy 16 HTTPS + 11 cloud-net internal verifier
│   ├── renew-ssl.sh                # Safe expiry-checked Let's Encrypt renewal with EXIT trap
│   ├── backup.sh                   # Automated MariaDB + MinIO + configs backup (SHA256, mode 600)
│   └── restore.sh                  # One-command disaster recovery restore
├── storage/                        # MinIO S3 seed assets & automated boto3 bucket initializer
├── tests/
│   └── test_app.py                 # 31 automated pytest tests (0 deprecation warnings)
├── web/                            # Nginx static frontend, 3-post blog, LB tester & Student SPA
├── docker-compose.yml              # 12-container orchestration on static subnet 10.10.10.0/24
├── docker-compose.prod.yml         # Hardened production override (closed ports, resource limits, logs)
├── Makefile                        # DevOps lifecycle commands
├── ROADMAP.md                      # Product & commercial roadmap (v1.0 → v3.0)
├── CHANGELOG.md                    # Release history
├── CODE_OF_CONDUCT.md              # Contributor Covenant v2.1
├── CONTRIBUTING.md                 # GitFlow & Conventional Commits guidelines
├── SECURITY.md                     # Security & secret hygiene policy
└── LICENSE                         # MIT License
```

---

## 👨‍💻 Author & License

- **Author:** Phạm Hoài Thương (`52300262`) — Cloud & DevOps Engineer
- **GitHub:** [@Terrykozte](https://github.com/Terrykozte)
- **Docker Hub:** [hub.docker.com/u/terrykozte](https://hub.docker.com/u/terrykozte)
- **License:** Distributed under the [MIT License](LICENSE).
