# Contributing to MyMiniCloud

Thank you for your interest in contributing to **MyMiniCloud**!

## Development Workflow

1. Fork the repository and create a feature branch from `main`:
   ```bash
   git checkout -b feat/your-feature-name
   ```
2. Follow [Conventional Commits](https://www.conventionalcommits.org/) for commit messages:
   - `feat:` — New features or services
   - `fix:` — Bug fixes
   - `docs:` — Documentation updates
   - `ci:` — GitHub Actions and build automation
   - `refactor:` — Code refactoring without behavior changes
   - `chore:` — Maintenance and configuration
3. Validate locally before pushing:
   ```bash
   make validate
   ```
4. Never commit `.env`, `*.pem`, `*.key`, or certificate files under `proxy/certs/`.
5. Open a Pull Request describing the motivation, architecture impact, and verification steps.
