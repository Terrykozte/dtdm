<div align="center">

<img src="docs/assets/social-preview.jpg" alt="MyMiniCloud — 9-Server Cloud Infrastructure Stack" width="100%" />

# ☁️ MyMiniCloud — Self-Hosted 9-Server Cloud Infrastructure Stack

**Production-grade, self-hosted private cloud platform orchestrating 9 core cloud server layers (12 Docker containers) behind Let's Encrypt HTTPS TLS 1.3, Round-Robin Load Balancing, MariaDB 11 Student CRUD, Keycloak 26 OIDC SSO, MinIO S3, Bind9 Internal DNS, Prometheus, Grafana, OpenAPI Swagger & VeganGlow Next.js 16 — deployed live on AWS EC2 at ~90% lower cost than equivalent managed cloud services.**

[![AWS Demo Status](https://img.shields.io/badge/AWS%20Live%20Demo-Paused%20(Cost%20Optimized)-f59e0b?style=flat&logo=amazonwebservices&logoColor=white)](#-quick-start--run-complete-demo-locally-no-aws-required)
[![Local Demo](https://img.shields.io/badge/Local%20Demo-Docker%20Compose%20Ready-10b981?style=flat&logo=docker&logoColor=white)](#-quick-start--run-complete-demo-locally-no-aws-required)
[![Tests](https://img.shields.io/badge/Tests-31%20Pytest%20Passing-22c55e?style=flat&logo=pytest&logoColor=white)](tests/test_app.py)
[![Security](https://img.shields.io/badge/Security-OWASP%20Headers%20%2B%20Gunicorn%20Non--Root-0284c7?style=flat&logo=owasp&logoColor=white)](SECURITY.md)
[![OpenAPI 3.0](https://img.shields.io/badge/OpenAPI-3.0.3%20Swagger-85EA2D?style=flat&logo=swagger&logoColor=black)](docs/openapi.yaml)
[![HTTPS TLS 1.3](https://img.shields.io/badge/HTTPS-Let's%20Encrypt%20TLS%201.3-059669?logo=letsencrypt&logoColor=white)](proxy/nginx.conf)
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

[🚀 Run Local Demo](#-quick-start--run-complete-demo-locally-no-aws-required) · [📸 Screenshots](#-production-showcase-screenshots) · [📘 OpenAPI Spec](docs/openapi.yaml) · [🏗️ Architecture & ROI](docs/ARCHITECTURE.md) · [🔒 Security](SECURITY.md) · [🗺️ Roadmap](ROADMAP.md)

</div>

> [!NOTE]
> **AWS Live Server Status (Cost Optimization):** The public AWS EC2 Singapore (`ap-southeast-1`) demo instance (`18-140-70-14.sslip.io`) has been **paused / decommissioned** after project completion to avoid ongoing cloud billing. All source code, Dockerfiles, configurations, automated tests, and screenshots are 100% preserved — follow the [Local Quick Start](#-quick-start--run-complete-demo-locally-no-aws-required) below to spin up the entire **12-container MyMiniCloud stack** locally in under 2 minutes.

---

## 📸 Production Showcase (Screenshots)

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/01-portal-https.png" alt="MyMiniCloud HTTPS Portal" />
      <br /><strong>🌐 MyMiniCloud Unified Portal (TLS 1.3 / Local HTTP)</strong>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/02-student-crud.png" alt="Student Management CRUD UI" />
      <br /><strong>🎓 Full-Stack Student Management (MariaDB 11 CRUD)</strong>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="docs/screenshots/03-backend-console.png" alt="Backend 5-Tab Control Console" />
      <br /><strong>⚙️ 5-Tab Backend Console (REST · OIDC JWT · DNS · Verify)</strong>
    </td>
    <td align="center" width="50%">
      <img src="docs/screenshots/04-veganglow-store.png" alt="VeganGlow Next.js 16 Storefront" />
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

## 🚀 Quick Start — Run Complete Demo Locally (No AWS Required)

> **Live AWS Server Notice:** The AWS EC2 Singapore (`ap-southeast-1`) demo server (`18-140-70-14.sslip.io`) has been temporarily paused to optimize cloud costs. You can reproduce the **entire 9-server (12-container) platform** locally on Windows, macOS, or Linux with **Docker Desktop / Docker Engine** in under 2 minutes — no TLS certificates or cloud account required.

### 1. Prerequisites
- **Docker** & **Docker Compose v2** (`docker compose version`)
- **4 GB+ free RAM** recommended (runs MariaDB 11, Keycloak 26, MinIO, Prometheus, Grafana, Bind9, Next.js 16, Flask/Gunicorn & Nginx)

### 2. Clone & Launch the Full Stack
```bash
git clone https://github.com/Terrykozte/dtdm.git
cd dtdm

# Create local environment file from template (never commit .env)
cp .env.example .env

# Build and launch all 12 containers (Nginx automatically switches to local HTTP :80 mode when TLS certs are absent)
docker compose up -d --build

# Wait ~30-45 seconds for MariaDB & Keycloak initialization, then verify container status
docker compose ps
```

### 3. Explore Every Service Locally

| Service | Local Demo URL | Default Demo Credentials / Highlights |
| :--- | :--- | :--- |
| **MyMiniCloud Portal** | `http://localhost/` | Unified service portal behind Nginx Round-Robin LB |
| **Student Management (CRUD)** | `http://localhost/students.html` | Full MariaDB 11 CRUD, KPI cards, Dark/Light theme, JSON & CSV export |
| **Swagger OpenAPI 3.0 Docs** | `http://localhost/api/docs` | Interactive Swagger UI + [openapi.yaml](docs/openapi.yaml) (`v2.2.0`) |
| **Backend Console (5 Tabs)** | `http://localhost/api/` | REST Playground, OIDC JWT Tester, MariaDB Viewer, Bind9 DNS GUI, System Verifier |
| **Compliance Audit Logs** | `http://localhost/api/audit-logs` | Live CRUD mutation history persisted in `studentdb.audit_logs` |
| **Load Balancer Test** | `http://localhost/lb-test.html` | 10-request Round-Robin visualizer (`Web1` ↔ `Web2`) with `X-Upstream` IP |
| **Technical Blog (3 Posts)** | `http://localhost/blog/` | Static Nginx blog with custom SVG illustrations |
| **Keycloak Admin & SSO** | `http://localhost:8081/auth/admin/` | Admin: `admin` / `admin` · Student SSO (`realm_52300262`): `sv01` / `sv01@123` |
| **MinIO S3 Console** | `http://localhost:9001/` | `minioadmin` / `minioadmin` (buckets: `demo`, `profile-pics`, `documents`) |
| **Prometheus Monitoring** | `http://localhost:9090/targets` | 5/5 active targets + 5 alerting rules (`http://localhost:9090/alerts`) |
| **Grafana Dashboard** | `http://localhost:3000/` | `admin` / `admin` → Dashboard **System Health of 52300262** |
| **VeganGlow Storefront** | `http://localhost:3001/` | Containerized Next.js 16 e-commerce storefront |

### 4. Verify & Tear Down Locally
```bash
# Run the 11-service internal cloud-net verifier via API
curl -s http://localhost/api/system-check

# Run all 31 automated unit & API tests (zero deprecation warnings)
pip install -r app/requirements.txt -r requirements-dev.txt
pytest -v -W error::DeprecationWarning

# Stop containers (preserve database volumes) or remove everything cleanly
docker compose down        # keep data
docker compose down -v     # full cleanup
```

> **Re-deploying to Cloud (AWS EC2 / VPS) with Let's Encrypt HTTPS TLS 1.3:** Run `sudo ./scripts/install.sh` on any Ubuntu server with ports `80`/`443` open. Nginx automatically switches to `proxy/nginx.conf` once Let's Encrypt certificates are issued.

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
├── proxy/                          # Nginx TLS 1.3 Gateway (nginx.conf) & local HTTP demo (nginx.http.conf)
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
