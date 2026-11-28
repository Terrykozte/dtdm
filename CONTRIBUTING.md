# Contributing to MyMiniCloud

Thank you for your interest in contributing to **MyMiniCloud**!

## GitFlow Branching Strategy

This repository follows a clean **GitFlow** workflow:

| Branch | Purpose |
| :--- | :--- |
| `main` | Production-ready releases deployed to AWS EC2 (`v2.2.0`, etc.) |
| `develop` | Primary integration branch for ongoing development and testing |
| `feat/<name>` | New features or services branched from `develop` |
| `fix/<name>` | Bug fixes branched from `develop` |
| `hotfix/<name>` | Urgent production fixes branched from `main` |

## Development Workflow

1. Sync `develop` and create your feature branch:
   ```bash
   git checkout develop
   git pull origin develop
   git checkout -b feat/your-feature-name
   ```
2. Follow [Conventional Commits](https://www.conventionalcommits.org/) for commit messages:
   - `feat:` — New features or services
   - `fix:` — Bug fixes
   - `docs:` — Documentation updates
   - `refactor:` — Code refactoring without behavior changes
   - `chore:` — Maintenance and configuration
3. Validate and run the full zero-warning test suite locally before pushing:
   ```bash
   make validate
   make test
   ```
4. Never commit `.env`, `*.pem`, `*.key`, or certificate files under `proxy/certs/`.
5. Open a Pull Request targeting `develop` (or `main` for scheduled releases) describing the motivation, architecture impact, and verification steps.
