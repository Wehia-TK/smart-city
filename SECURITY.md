# Security policy

## Supported versions

Only the latest release on `main` and the current `develop` branch receive security fixes.

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Report it privately through GitHub instead: on the repository's **Security** tab, choose
**Report a vulnerability**. Include what you found, how to reproduce it, and what an attacker
could do with it.

We aim to acknowledge a report within 3 working days and to agree on a fix and disclosure date
with you.

## What is in scope

- The Flask API in `backend/`
- The Flutter app in `app/`
- The ESP32 firmware in `firmware/`
- Infrastructure code and pipelines in `infra/` and `.github/`

The demo build ships with demo credentials and simulated payments by design; reports about those
are welcome only if they also affect a staging or production deployment.

## How this repository is protected

- Secret scanning with push protection, Dependabot alerts and security updates
- CodeQL code scanning, and Trivy scanning of dependencies, images and infrastructure code
- Protected `main` and `develop` branches: pull requests and passing checks required, no force pushes
- GitHub Actions use pinned action versions, read-only tokens by default, and OIDC to Azure
  instead of stored cloud credentials
