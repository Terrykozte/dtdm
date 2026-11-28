<div align="center">

# ☁️ MyMiniCloud — 9-Server Cloud Infrastructure & DevOps Stack

**Production-grade containerized mini-cloud simulating 9 core cloud server layers (12 Docker containers) with Let's Encrypt HTTPS TLS 1.3 Termination, Round-Robin Load Balancing, Full-Stack Student Management CRUD, Keycloak OIDC SSO, MinIO S3, Bind9 Internal DNS, Prometheus, Grafana & VeganGlow Next.js 16 on AWS EC2.**

[![Production Status](https://img.shields.io/badge/Status-Live%20Production-10b981?style=flat&logo=statuspage&logoColor=white)](https://18-140-70-14.sslip.io/api/#verify)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![HTTPS TLS 1.3](https://img.shields.io/badge/HTTPS-Let's%20Encrypt%20TLS%201.3-059669?logo=letsencrypt&logoColor=white)](https://18-140-70-14.sslip.io/)
[![AWS EC2](https://img.shields.io/badge/Cloud-AWS%20EC2%20Singapore-FF9900?logo=amazonwebservices&logoColor=white)](https://18-140-70-14.sslip.io/)
[![Docker](https://img.shields.io/badge/Docker-12%20Containers-2496ED?logo=docker&logoColor=white)](https://hub.docker.com/u/terrykozte)

![Nginx](https://img.shields.io/badge/Nginx-Gateway%20%26%20LB-009639?style=flat-square&logo=nginx&logoColor=white)
![Flask](https://img.shields.io/badge/Python%203.11-Flask%20REST%20API-000000?style=flat-square&logo=flask&logoColor=white)
![MariaDB](https://img.shields.io/badge/MariaDB-11-003545?style=flat-square&logo=mariadb&logoColor=white)
![Keycloak](https://img.shields.io/badge/Keycloak-26%20OIDC-4D4D4D?style=flat-square&logo=keycloak&logoColor=white)
![MinIO](https://img.shields.io/badge/MinIO-S3%20Storage-C72E49?style=flat-square&logo=minio&logoColor=white)
![Prometheus](https://img.shields.io/badge/Prometheus-Monitoring-E6522C?style=flat-square&logo=prometheus&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-Dashboards-F46800?style=flat-square&logo=grafana&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16%20VeganGlow-000000?style=flat-square&logo=nextdotjs&logoColor=white)

[🌐 Live HTTPS Portal](https://18-140-70-14.sslip.io/) · [🎓 Student CRUD](https://18-140-70-14.sslip.io/students.html) · [⚙️ API Console](https://18-140-70-14.sslip.io/api/) · [📊 Grafana](https://grafana.18-140-70-14.sslip.io/d/system-health-52300262/system-health-of-52300262) · [🌿 VeganGlow](https://veganglow.18-140-70-14.sslip.io/) · [🐳 Docker Hub](https://hub.docker.com/u/terrykozte)

</div>

---

## 📋 Overview

**MyMiniCloud** is an end-to-end Cloud Computing & DevOps infrastructure project built and deployed live on **AWS EC2 (Ubuntu 22.04 LTS, `ap-southeast-1` Singapore, IP `18.140.70.14`)**. It orchestrates **12 Docker containers** across an isolated static-IP bridge network (`cloud-net: 10.10.10.0/24`) behind a single **Nginx HTTPS API Gateway** terminating **Let's Encrypt TLS 1.3** certificates across **8 SNI virtual hosts**.

### Key Highlights
- **🔒 Production HTTPS & 8 SNI Virtual Hosts:** Trusted Let's Encrypt SAN certificate with TLS 1.2/1.3, HTTP/2, HSTS, and automatic HTTP `301` → HTTPS redirection.
- **⚖️ High-Availability Load Balancing:** Round-Robin upstream distribution across `web-frontend-server1` and `web-frontend-server2` with `X-Upstream` container IP telemetry.
- **🎓 Full-Stack Student Management (MariaDB 11 + Flask):** Full CRUD, multi-criteria filtering, sorting, pagination, KPI analytics, JSON bulk import, and UTF-8 Excel CSV export.
- **🔐 Centralized IAM & OIDC Security:** Keycloak 26 managing `realm_52300262` and `realm_sv001` with RS256 asymmetric JWT verification via JWKS (`/certs`) protecting `/api/secure`.
- **🧭 Internal Service Discovery (Bind9 DNS):** Authoritative private DNS zone `cloud.local` with 13 `A` / `CNAME` records + interactive web UDP DNS lookup console.
- **📈 Full-Stack Observability:** Prometheus + Node Exporter + MinIO + Nginx metrics (`5/5 UP`), 1-click multi-panel PromQL graph links, and provisioned Grafana dashboard (`System Health of 52300262`).
- **🛍️ Real-World App Deployment:** Containerized **VeganGlow** Next.js 16 e-commerce storefront published on Docker Hub (`terrykozte/veganglow:latest`).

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

All endpoints run behind Let's Encrypt TLS 1.3 on `18.140.70.14`:

| Service | Production HTTPS URL | Highlights |
| :--- | :--- | :--- |
| **MyMiniCloud Portal** | [https://18-140-70-14.sslip.io/](https://18-140-70-14.sslip.io/) | Unified service directory, live status bar, auto `301` HTTPS redirect |
| **Student Management (CRUD)** | [https://18-140-70-14.sslip.io/students.html](https://18-140-70-14.sslip.io/students.html) | Full CRUD on MariaDB 11, KPI cards, Dark/Light theme, JSON & CSV export |
| **Backend Console (5 Tabs)** | [https://18-140-70-14.sslip.io/api/](https://18-140-70-14.sslip.io/api/) | REST Playground, OIDC JWT Tester, MariaDB Viewer, Bind9 DNS GUI, System Verifier |
| **Load Balancer Test** | [https://18-140-70-14.sslip.io/lb-test.html](https://18-140-70-14.sslip.io/lb-test.html) | 10-request Round-Robin visualizer with `X-Upstream` container IP inspection |
| **Technical Blog (3 Posts)** | [https://18-140-70-14.sslip.io/blog/](https://18-140-70-14.sslip.io/blog/) | Static Nginx blog with custom SVG illustrations |
| **Keycloak Admin & SSO** | [https://keycloak.18-140-70-14.sslip.io/auth/admin/](https://keycloak.18-140-70-14.sslip.io/auth/admin/) | Realms `realm_52300262` & `realm_sv001`, OIDC client `flask-app` |
| **MinIO S3 Console** | [https://minio.18-140-70-14.sslip.io/](https://minio.18-140-70-14.sslip.io/) | S3 buckets `demo`, `profile-pics`, `documents` + HTTPS public assets (`s3.*`) |
| **Prometheus 1-Click Graphs** | [https://18-140-70-14.sslip.io/prom-graph](https://18-140-70-14.sslip.io/prom-graph) | Pre-loaded 5-panel live PromQL dashboard & [5/5 UP Targets](https://prometheus.18-140-70-14.sslip.io/targets) |
| **Grafana Dashboard** | [https://grafana.18-140-70-14.sslip.io/d/system-health-52300262/system-health-of-52300262](https://grafana.18-140-70-14.sslip.io/d/system-health-52300262/system-health-of-52300262) | Real-time CPU, RAM, Network RX/TX, Load Average & Target status |
| **VeganGlow Storefront** | [https://veganglow.18-140-70-14.sslip.io/](https://veganglow.18-140-70-14.sslip.io/) | Containerized Next.js 16 e-commerce application |

---

## 🖥️ 9 Core Cloud Server Layers (12 Containers)

| # | Server Layer | Container Name | Internal IP | Internal / Host Port | Stack |
| :-: | :--- | :--- | :---: | :---: | :--- |
| **1** | **Web Frontend** | `web-frontend-server` | `10.10.10.10` | `80` / `8080` | Nginx Alpine (Portal, Blog, Student SPA) |
| **1b** | *Web Replica (LB)* | `web-frontend-server2` | `10.10.10.11` | `80` / `8082` | Nginx Alpine (Round-Robin peer) |
| **1c** | *E-Commerce App* | `veganglow-web` | `10.10.10.12` | `3000` / `3001` | Next.js 16 (`terrykozte/veganglow:latest`) |
| **2** | **Application Backend** | `application-backend-server` | `10.10.10.20` | `8081` / `8085` | Python 3.11 + Flask + PyMySQL + python-jose |
| **3** | **Relational Database** | `relational-database-server` | `10.10.10.30` | `3306` / `3306` | MariaDB 11 (`studentdb`, `minicloud`) |
| **4** | **Identity / Auth (IAM)** | `authentication-identity-server` | `10.10.10.40` | `8080` / `8081` | Keycloak 26 (OIDC, RS256 JWT) |
| **5** | **Object Storage (S3)** | `object-storage-server` | `10.10.10.50` | `9000,9001` | MinIO S3 API & Web Console |
| **6** | **Internal DNS** | `internal-dns-server` | `10.10.10.53` | `53` / `1053` | ISC Bind9 9.18 (`*.cloud.local`) |
| **7** | **Monitoring (TSDB)** | `monitoring-prometheus-server` | `10.10.10.60` | `9090` / `9090` | Prometheus + PromQL |
| **7b** | *Host Exporter* | `monitoring-node-exporter-server` | `10.10.10.61` | `9100` / `9100` | Prometheus Node Exporter |
| **8** | **Visualization** | `monitoring-grafana-dashboard-server` | `10.10.10.70` | `3000` / `3000` | Grafana OSS (Auto-provisioned) |
| **9** | **API Gateway / LB** | `api-gateway-proxy-server` | `10.10.10.80` | `80,443` | Nginx Stable (TLS 1.3, 8 SNI hosts, LB) |

---

## ⚡ Backend REST API Reference

Base paths: `https://18-140-70-14.sslip.io/api` or `https://api.18-140-70-14.sslip.io`

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Interactive 5-tab Backend Console (HTML) or API specification (`?format=json`) |
| `GET` | `/health` | Backend liveness & MariaDB TCP connectivity status |
| `GET` | `/hello` | Basic JSON service verification |
| `GET` | `/secure` | Protected endpoint verifying Keycloak RS256 Bearer JWT via JWKS |
| `POST` | `/oidc-token` | Token exchange proxy against Keycloak (`realm_52300262` / `realm_sv001`) |
| `GET` | `/dns-check` | Live RFC 1035 UDP DNS resolver against Bind9 (`?host=minio.cloud.local`) |
| `GET` | `/system-check` | Automated end-to-end health check across all 9 servers & 10 extensions |
| `GET` | `/student` | Static JSON student directory (HTML view or `?format=json`) |
| `GET` | `/notes` | MariaDB `minicloud.notes` table records |
| `GET` | `/students-db` | Full MariaDB student list (`?q=&major=&status=&gender=&sort=&order=&format=json\|csv`) |
| `GET` | `/students-db/stats` | Aggregated KPI metrics (total, active, average GPA, major distribution) |
| `GET` | `/students-db/export` | Download student dataset as UTF-8 BOM Excel CSV or JSON |
| `POST` | `/students-db` | Create student record with full schema validation & duplicate guard |
| `PUT` / `PATCH` | `/students-db/<id>` | Update student record in MariaDB |
| `DELETE` | `/students-db/<id>` | Delete student record by ID |
| `POST` | `/students-db/bulk-delete` | Batch delete selected student records |
| `POST` | `/students-db/import` | Batch JSON student import |
| `POST` | `/students-db/reset-demo` | Restore default seed records cleanly |

---

## 🚀 Quick Start

### Prerequisites
- [Docker Engine](https://docs.docker.com/engine/install/) 24+ & Docker Compose v2
- `make` (optional, for convenience targets)

### Run Locally
```bash
# 1. Clone repository
git clone https://github.com/Terrykozte/dtdm.git
cd dtdm

# 2. Copy environment template
cp .env.example .env

# 3. Build & start all 12 containers
docker compose up -d --build
# or: make up

# 4. Verify container health
docker compose ps
```

### Published Docker Hub Images
- `terrykozte/myminicloud-web:latest` — [Docker Hub](https://hub.docker.com/r/terrykozte/myminicloud-web)
- `terrykozte/myminicloud-app:latest` — [Docker Hub](https://hub.docker.com/r/terrykozte/myminicloud-app)
- `terrykozte/veganglow:latest` — [Docker Hub](https://hub.docker.com/r/terrykozte/veganglow)

---

## 🔄 CI/CD & Auto-Configuration Pipeline

MyMiniCloud includes a complete **GitFlow CI/CD & automated provisioning** workflow (`ci/ci-cd.yml`, `scripts/auto-configure.sh`, `scripts/healthcheck.sh`, and `.github/dependabot.yml`):

```mermaid
flowchart LR
    Push["🔀 Git Push / PR<br/>(develop → main)"] --> Val["🧪 1. Lint & Validate<br/>Python · JSON · YAML · Compose"]
    Val --> Build["🐳 2. Docker Buildx<br/>Build & Smoke-Test Images"]
    Build --> Hub["📦 3. Docker Hub<br/>Push :latest & :sha"]
    Hub --> Deploy["☁️ 4. AWS EC2 Auto-Deploy<br/>scripts/auto-configure.sh"]
    Deploy --> Verify["✅ 5. Post-Deploy Verify<br/>14 HTTPS + 11 Internal Checks"]
```

### Automated Operations Commands
```bash
# Validate Python, JSON, YAML, Shell scripts & Docker Compose
make validate

# Zero-touch server provisioning, DB migration, TLS & zero-downtime Nginx reload
make auto-config

# Run full 14-endpoint HTTPS + 11-service internal healthcheck
make healthcheck
```

---

## 📁 Repository Structure

```text
.
├── .github/
│   ├── ISSUE_TEMPLATE/             # Bug report & feature request templates
│   ├── PULL_REQUEST_TEMPLATE.md    # Standard PR checklist
│   └── dependabot.yml              # Weekly automated Docker, pip & Actions dependency updates
├── ci/
│   └── ci-cd.yml                   # 4-stage GitHub Actions CI/CD pipeline (Validate → Build → Publish → EC2 Deploy)
├── scripts/
│   ├── auto-configure.sh           # Zero-touch EC2 provisioning, DB migration, TLS renewal & Nginx reload
│   └── healthcheck.sh              # Post-deploy HTTPS TLS 1.3 & 11-service cloud-net verifier
├── app/                            # Flask REST API, CRUD UI, OIDC verifier & Bind9 UDP client
├── auth/                           # Keycloak realm exports (realm_52300262, realm_sv001)
├── db/                             # MariaDB init scripts, schema migration & CRUD SQL demo
├── dns/                            # Bind9 configuration & authoritative zone db.cloud.local
├── grafana/                        # Provisioned Prometheus datasource & system-health dashboard
├── monitor/                        # Prometheus scrape config (node, web1, web2, minio, prometheus)
├── proxy/                          # Nginx TLS 1.3 API Gateway, 8 SNI virtual hosts & Round-Robin LB
├── storage/                        # MinIO S3 seed assets & automated boto3 bucket initializer
├── web/                            # Nginx static frontend, 3-post blog, LB tester & Student SPA
├── docker-compose.yml              # 12-container orchestration on static subnet 10.10.10.0/24
├── Makefile                        # DevOps lifecycle commands
├── .env.example                    # Safe environment configuration template
├── CHANGELOG.md                    # Release history
├── CONTRIBUTING.md                 # Contribution guidelines
├── SECURITY.md                     # Security & secret hygiene policy
└── LICENSE                         # MIT License
```

---

## 👨‍💻 Author & License

- **Author:** Phạm Hoài Thương (`52300262`) — Software Engineering / Cloud Computing
- **GitHub:** [@Terrykozte](https://github.com/Terrykozte)
- **Docker Hub:** [hub.docker.com/u/terrykozte](https://hub.docker.com/u/terrykozte)
- **License:** Distributed under the [MIT License](LICENSE).
