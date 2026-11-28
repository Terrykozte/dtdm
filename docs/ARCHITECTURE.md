# 🏗️ MyMiniCloud — System Architecture & Commercial Cost Analysis

## 1. Design Goals

MyMiniCloud demonstrates how to run an entire enterprise-style 9-layer cloud platform (Reverse Proxy/TLS, Load Balancing, Application API, Relational DB, OIDC IAM, S3 Object Storage, Internal DNS, Time-Series Monitoring, Dashboards, and a Next.js Storefront) inside a single reproducible Docker Compose stack on AWS EC2 with **zero vendor lock-in**.

---

## 2. Network & Security Topology

- **Single Public Entrypoint (`api-gateway-proxy-server` — `10.10.10.80`):**
  - Terminates **Let's Encrypt TLS 1.2 / 1.3** certificates with HTTP/2 & HSTS across **8 SNI virtual hosts**.
  - Enforces automatic `301` HTTP → HTTPS redirection for external traffic while keeping localhost health endpoints reachable inside Docker.
  - Uses two isolated Round-Robin upstreams (`web_backend` and `web_whoami`) to guarantee deterministic 50/50 distribution across `web-frontend-server1` and `web-frontend-server2`.
- **Private Static-IP Subnet (`cloud-net: 10.10.10.0/24`):**
  - Every container receives a deterministic IP (`10.10.10.10`–`10.10.10.80`) mirrored in the authoritative Bind9 DNS zone (`dns/db.cloud.local`).
  - In production hardening mode (`docker-compose.prod.yml`), all backend/database/admin ports (`3306`, `8080`, `8081`, `8085`, `9090`, `9100`) are removed from public exposure — only ports `80` and `443` face the Internet.

---

## 3. Authentication Flow (Keycloak OIDC RS256)

```mermaid
sequenceDiagram
    participant C as Client (Web / API)
    participant G as Nginx TLS 1.3 Gateway
    participant K as Keycloak 26 (realm_52300262)
    participant A as Flask App Backend

    C->>G: POST /api/oidc-token (sv01, client=flask-app)
    G->>A: Forward over cloud-net
    A->>K: OIDC Password / Token Exchange
    K-->>A: Signed RS256 JWT Access Token
    A-->>C: access_token
    C->>G: GET /api/secure (Authorization: Bearer JWT)
    G->>A: Forward request
    A->>K: Fetch & cache JWKS Public Keys (/certs)
    A->>A: Verify RS256 signature & realm claim
    A-->>C: 200 OK (preferred_username, realm, exp)
```

---

## 4. Business Case & Cloud Cost Optimization (ROI)

Running equivalent managed services individually on public cloud providers quickly becomes expensive for startups, SMEs, and university labs. MyMiniCloud consolidates all 9 layers onto a single hardened AWS EC2 instance (`t3.small` / `t3.medium`):

| Cloud Capability | Equivalent Managed AWS Services | Managed Est. / Month | MyMiniCloud Self-Hosted | Monthly Cost |
| :--- | :--- | :---: | :--- | :---: |
| Load Balancer + TLS | AWS ALB + ACM | ~\$22 | Nginx TLS 1.3 + Let's Encrypt | Included |
| Relational Database | Amazon RDS MariaDB (`db.t3.small`) | ~\$32 | MariaDB 11 + Automated Backup | Included |
| Identity / SSO (IAM) | Auth0 / Cognito Custom Domain | ~\$35 | Keycloak 26 OIDC | Included |
| Object Storage | Amazon S3 + CloudFront | ~\$15 | MinIO S3 Compatible | Included |
| Private DNS | Route 53 Private Hosted Zone | ~\$2 | Bind9 (`*.cloud.local`) | Included |
| Observability | Managed Prometheus + Grafana | ~\$85 | Prometheus + Node Exporter + Grafana | Included |
| App & Web Hosting | ECS Fargate (4 tasks) | ~\$45 | Docker Compose (12 containers) | ~\$18–\$25 (EC2 + EBS) |
| **Total Monthly Spend** | **Managed Multi-Service Stack** | **~\$236 / mo** | **MyMiniCloud All-in-One Node** | **~\$18–\$25 / mo (~90% savings)** |

### Commercial & Self-Hosted Use Cases
- **SME Internal Platforms:** Deploy HR/Student/CRM portals with enterprise SSO (Keycloak), S3 document storage (MinIO), and full Grafana observability out of the box.
- **Dev / Staging Cloud-in-a-Box:** Spin up an identical production-like 9-server environment per team or client in under 2 minutes with `make auto-config`.
- **Backup & Disaster Recovery:** Scheduled nightly `scripts/backup.sh` with SHA256 verification, 14-day retention, optional AWS S3 off-site sync, and 1-command `scripts/restore.sh`.
