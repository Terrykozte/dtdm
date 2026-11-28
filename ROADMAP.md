# 🗺️ Product & Engineering Roadmap

## ✅ v1.0.0 — Core 9-Server Cloud Foundation (Shipped)
- [x] 12-container Docker Compose stack on isolated `cloud-net` (`10.10.10.0/24`)
- [x] Nginx API Gateway & Round-Robin Load Balancer (`Web1` ↔ `Web2`)
- [x] MariaDB 11, Keycloak 26 OIDC, MinIO S3, Bind9 DNS, Prometheus, Grafana & VeganGlow Next.js 16
- [x] Live deployment on AWS EC2 Singapore (`18.140.70.14`) & Docker Hub publishing

## ✅ v2.0.0 — Production HTTPS TLS 1.3 & Full-Stack Management (Shipped)
- [x] Let's Encrypt SAN certificate with TLS 1.3, HTTP/2, HSTS & 8 SNI virtual hosts
- [x] Full-Stack Student Management SPA (`/students.html`) with KPI analytics, CSV/JSON import & export
- [x] 5-Tab Interactive Backend Console (`/api/`): REST Playground, OIDC JWT Tester, MariaDB Viewer, Bind9 UDP DNS GUI, and 11-check System Verifier
- [x] 1-Click Prometheus multi-metric & multi-panel graph gateway routes (`/prom-one`, `/prom-graph`)

## ✅ v2.1.0 — Commercial Readiness, Testing & Disaster Recovery (Current Release)
- [x] Automated `pytest` test suite (`tests/test_app.py`) covering validation, SQL safety, OIDC security & DNS decoding
- [x] OpenAPI 3.0.3 specification (`docs/openapi.yaml`) & interactive Swagger UI (`/api/docs`)
- [x] Automated Backup & 1-Command Restore scripts (`scripts/backup.sh`, `scripts/restore.sh`)
- [x] Hardened Production Compose override (`docker-compose.prod.yml`) with closed internal ports & resource limits
- [x] Architecture deep-dive, Cloud Cost Optimization ROI analysis & 100/100 Community Health files

## 🚧 v2.2.0 — Infrastructure-as-Code & Edge Security (Planned)
- [ ] Terraform IaC module (`infra/terraform/`) for 1-command AWS VPC, EC2, EBS & Security Group provisioning
- [ ] Custom domain integration with Cloudflare DNS & WAF rate-limiting
- [ ] Grafana Alerting webhooks to Telegram / Discord / Slack on CPU > 85% or target down

## 🔮 v3.0.0 — High-Availability Multi-Node Cluster (Future)
- [ ] Kubernetes manifests & Helm Chart (`charts/myminicloud/`) for multi-node auto-scaling (HPA)
- [ ] MariaDB Galera / Primary-Replica replication & multi-node MinIO Erasure Coding
- [ ] Multi-tenant Keycloak realms & per-tenant SaaS provisioning CLI
