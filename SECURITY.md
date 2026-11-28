# Security Policy

## Security Architecture

MyMiniCloud enforces defense-in-depth practices across the containerized stack:

1. **Transport Security (TLS 1.3):** External web traffic is terminated at `api-gateway-proxy-server` using Let's Encrypt certificates (`TLSv1.2` / `TLSv1.3`), HTTP/2, HSTS, and automatic `301` HTTPS redirection.
2. **Authentication & Authorization (OIDC RS256):** Protected API endpoints (`/api/secure`) verify asymmetric `RS256` JWT signatures against Keycloak's JWKS endpoint (`/protocol/openid-connect/certs`) without storing user credentials in the application tier.
3. **Network Segmentation:** All 12 containers communicate on a private Docker bridge subnet (`cloud-net: 10.10.10.0/24`). Database credentials for the application backend (`appuser`) are scoped separately from administrative `root` privileges.
4. **Secret Hygiene:** Private keys (`*.pem`, `*.key`), environment files (`.env`, `keys-backup.*`), and TLS certificate directories (`proxy/certs/`) are strictly excluded via `.gitignore`.

## Reporting a Vulnerability

If you discover a security issue in this repository, please open a private security advisory on GitHub or contact the maintainer directly rather than posting exploit details publicly.
