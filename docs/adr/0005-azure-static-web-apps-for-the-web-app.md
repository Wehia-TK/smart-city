# 0005. Azure Static Web Apps for the Flutter web app

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

The Flutter web build is a set of static files. Today the Flask app can serve them itself, and on
Vercel they were served as static assets. We want separate frontend and backend pipelines and
deployments, so the frontend needs its own host.

## Decision drivers

- Independent frontend and backend deployments
- Free or near-free hosting with a CDN, HTTPS and custom domains
- Simple deployment from GitHub Actions

## Options considered

1. **Azure Static Web Apps, Free plan**, calling the API on its own domain
2. **Serve the web build from the API container**
3. **Azure Storage static website** behind Azure CDN or Front Door

## Decision

We host the Flutter web app on **Azure Static Web Apps (Free)**, one per environment
(`staging.<domain>` and `app.<domain>`). The app calls the API at `api.staging.<domain>` and
`api.<domain>`; the API URL is passed in at build time (`--dart-define=API=...`), and the API
only accepts cross-origin requests from its own environment's web origin.

## Consequences

**Good**

- No cost; global CDN, free managed certificates and custom domains included
- Frontend releases do not rebuild or restart the API, and the reverse

**Bad, and what we do about it**

- The Free plan cannot link a backend, so the browser calls the API cross-origin; the API gets a
  per-environment CORS allow-list
- The web build is environment-specific (API URL baked in), so it is built per environment; the
  backend image is still built once and promoted

## Pros and cons of the options

### Serve from the API container

- Good: one deployment, no CORS
- Bad: frontend and backend cannot be deployed separately; static files use container CPU

### Storage static website + CDN / Front Door

- Good: very cheap storage
- Bad: Front Door has a fixed monthly fee; more resources to wire together

## Links

- [0004. Azure Container Apps for the API](0004-azure-container-apps-for-the-api.md)
