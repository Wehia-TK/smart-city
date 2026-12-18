# Environments

| | Development | Staging | Production |
|---|---|---|---|
| Where | A laptop (`python backend/demo_server/app.py` or Docker) | Azure, `rg-sc-staging-neu` | Azure, `rg-sc-prod-neu` |
| Deployed by | You | `cd-staging.yml` on every push to `develop` or `release/*` | `cd-production.yml` when `release.yml` tags `vx.y.z` |
| GitHub environment | — | `staging` (branches `develop`, `release/*`) | `Production` (tags `v*`) |
| Image | Built locally | Built once per git tree, tagged with its SHA | The same image, found by tree SHA, never rebuilt |
| Web app | Served by the Flask server | Static Web App, built against the staging API | Static Web App, built against the production API |
| API replicas | 1 | 0–2 (scales to zero) | 1–2 (always one warm) |
| Data | JSON file, or PostgreSQL in Docker | Database `sc_staging` on the shared server | Database `sc_prod` on the shared server |
| Devices | HTTP polling with the demo key | `staging-<node>` on the shared IoT Hub | `prod-<node>` on the shared IoT Hub |
| `SC_ENV` | `development` | `staging` | `production` |
| Secrets | Demo values | Key Vault `kv-sc-stg-neu-…` | Key Vault `kv-sc-prd-neu-…` |

**Region:** North Europe (`northeurope`) for everything; the Static Web Apps' management plane is in
West Europe because Static Web Apps is not offered in North Europe (content is served globally).

**Domain:** none for now (decision 2026-12-18). The apps use Azure's host names
(`*.azurecontainerapps.io`, `*.azurestaticapps.net`). The DNS zone module is ready for when a
domain is bought.

**Lifetime:** Azure environments exist only during a test cycle; see
[Terraform: test cycle](../infra/terraform.md#test-cycle). The always-on demo stays on Vercel until
the project decides to keep Azure running.

## What runs outside development only

- The API refuses to start with the demo signing secret, a secret under 32 characters, or a
  wildcard CORS origin.
- The demo device key is refused; nodes use IoT Hub identities.
- Health checks report the image's tree SHA (`/api/health` → `version`), which the deploy pipeline
  checks before it declares a rollout good.
