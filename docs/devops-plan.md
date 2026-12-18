# DevOps plan: Azure, Terraform, pipelines, security and documentation

Step-by-step plan for moving Smart Compound from Vercel to Azure with Terraform, GitHub Actions
pipelines, Trivy scanning, staging and production environments, and full documentation.
Each step lists what it produces and how we know it is done.

## Decisions so far

| # | Decision | Notes |
|---|---|---|
| D1 | **Public GitHub repository** | Unlocks environments, rulesets, required deployment reviewers, code scanning and secret push protection on the free plan. Full-history secret scan done on 2026-12-18: gitleaks, 100 commits, no leaks. |
| D2 | **Gitflow + Conventional Commits** | Done: `develop` branch, CONTRIBUTING.md, commit-msg hook, PR checks. |
| D3 | **One reusable deploy workflow**, called for `staging` and `production` | No duplicated pipeline YAML. |
| D4 | **Build once, promote the same image** | Prod never rebuilds. Images are tagged with the git *tree* SHA, which is identical on the release branch and on the merge into `main`, so prod finds the exact image staging tested. |
| D5 | **One shared Azure platform, two app environments** | One Postgres server (two databases), one IoT Hub (Free tier, device ids prefixed per environment), one registry, one Container Apps environment. Staging and production each get their own Container App, database, Static Web App and secrets. |
| D6 | **Required reviews: planned, switched off for now** | Rulesets and environment reviewers are written now with 0 required approvals and turned on after the project is graded. |
| D7 | **Frontend and backend split** | Flutter web on Azure Static Web Apps (Free), Flask API on Azure Container Apps. Separate pipelines, CORS allow-list per environment. |
| D8 | **Pay-as-you-go, Terraform only** | No Front Door, App Gateway, managed Redis or VNet integration. Everything in Azure is created by Terraform, except the state storage bootstrap (also Terraform, local state). |

## Progress

| Phase | Status |
|---|---|
| 0. Prerequisites | Done except 0.3 `az login` and 0.4 region and domain (waiting on the team) |
| 1. GitHub governance | Done (2026-12-18) |
| 2. Documentation skeleton and ADRs | Done (2026-12-18) |
| 3. Application readiness for Azure | Done (2026-12-18) |
| 4. Terraform | Code done (2026-12-18); applied only during test cycles |
| 5. CI pipelines | Done (2026-12-18); `conventions`, `ci-passed` and `trivy` required |
| 6. CD pipelines | Written (2026-12-18), not yet run against Azure; 6.5 (retire Vercel) on hold while Azure is not kept running |
| 7. IoT Hub | Code done (2026-12-18): API, Terraform, firmware (compiled, not yet run on a board), device simulator, device script. 7.4 (remove Redis) on hold while Vercel is the always-on deployment |
| 8. Diagrams | Done (2026-12-18): Mermaid in `docs/architecture/`, `docs/ci-cd/` and `docs/infra/`. The draw.io drawing with official Azure icons is left for the report |
| 9. Handover | Runbooks and cost estimates written (2026-12-18), each to be marked tested after a test cycle; README rewritten; 9.3 real costs and 9.4 reviewer rules after grading |

## Target architecture (summary)

```text
GitHub (public) ── OIDC ──► Azure subscription
                              │
  Shared platform (rg-sc-platform)          Per environment (rg-sc-staging / rg-sc-prod)
  ─────────────────────────────────         ─────────────────────────────────────────────
  Log Analytics + Application Insights      Container App  ca-sc-api-<env>  (Flask API)
  Container Registry (Basic)                Static Web App swa-sc-web-<env> (Flutter web)
  Container Apps environment (consumption)  Postgres database  sc_<env>
  PostgreSQL Flexible Server (B1ms)         Key Vault secrets  <env>-*
  Key Vault                                 User-assigned identity  id-sc-api-<env>
  IoT Hub (F1) + Event Grid system topic    Event Grid subscription  (devices/<env>-*)
  DNS zone                                  DNS records  <env> subdomains
  Budget alert
```

Hostnames: `app.<domain>` and `api.<domain>` for production, `staging.<domain>` and
`api.staging.<domain>` for staging.

Expected cost: about **$30–45 a month**, mostly the Postgres server (stoppable between demos),
the production Container App kept at one replica, and the registry. Staging scales to zero.

---

## Phase 0: prerequisites

| Step | What | Done when |
|---|---|---|
| 0.1 | Full-history secret scan (gitleaks, all refs) | ✅ Done, no findings |
| 0.2 | Make the repository public | ✅ Done, 2026-12-18 |
| 0.3 | Install Terraform, TFLint, Trivy and the Azure CLI locally; `az login` | Tools installed ✅ (Terraform 1.17.3, TFLint 0.66.0, Trivy 0.77.0); `az login` pending |
| 0.4 | Choose the Azure region and the domain; buy the domain at any registrar | Region and domain written in `docs/architecture/environments.md` |
| 0.5 | Delete the local `backup/pre-rewrite-*` tags once the rewritten history is confirmed | ✅ Done |

## Phase 1: GitHub governance

| Step | What | Done when |
|---|---|---|
| 1.1 | **Rulesets** for `main` and `develop`: block force pushes and deletion, require a pull request, require status checks (conventions, CI for changed parts, Trivy), require conversation resolution. Required approvals = **0 for now** (D6). | A direct push or force push to `main` is rejected |
| 1.2 | **Merge settings:** squash merge for `feature/*` → `develop` (the PR title becomes the Conventional Commit); merge commit for `release/*` and `hotfix/*` → `main` and the back-merge into `develop`; rebase merge off; auto-delete head branches | Settings match; documented in CONTRIBUTING.md |
| 1.3 | **Environments:** `staging` (deployments only from `develop` and `release/*`), `production` (only from tags `v*`). Reviewer rule written but off until after grading; "prevent self-review" on when it is turned on | Both environments exist with branch policies |
| 1.4 | **Security settings:** Dependabot alerts and security updates, secret scanning with push protection, private vulnerability reporting, code scanning (CodeQL default setup now; Trivy SARIF added in Phase 5) | Security tab shows all as enabled |
| 1.5 | **Dependabot** (`.github/dependabot.yml`): pip, pub, github-actions, terraform, docker; weekly, grouped, target branch `develop`, Conventional Commit prefixes | First Dependabot PRs appear against `develop` |
| 1.6 | **Actions hardening:** default `GITHUB_TOKEN` read-only, every workflow declares `permissions:`, third-party actions pinned to full commit SHAs (Dependabot keeps them current), `timeout-minutes` and `concurrency` on every job | A lint check (actionlint + zizmor) passes in CI |
| 1.7 | **Repo files:** CODEOWNERS, SECURITY.md, issue templates (bug, feature), LICENSE, `.editorconfig`, repo description and topics | Files on `develop` |
| 1.8 | **Releases and changelog:** `CHANGELOG.md` generated by git-cliff from Conventional Commits on each `release/x.y.z` branch; merging it into `main` tags `vx.y.z` and publishes a GitHub Release with the notes and the Android APK | A test release `v0.1.0` exists with notes |

> git-cliff fits Gitflow better than release-please, which expects to open its own release PRs
> against `main`.

## Phase 2: documentation skeleton and ADRs

| Step | What | Done when |
|---|---|---|
| 2.1 | `docs/` layout (below) with an index in `docs/README.md` | All folders exist with a README |
| 2.2 | ADR template (MADR) in `docs/adr/0000-template.md` | Template merged |
| 2.3 | First ADRs, written from decisions already made (list below) | ADRs 0001–0013 merged as *Accepted* |
| 2.4 | Markdown lint (markdownlint) and link check (lychee) in CI | Both run on PRs that touch `**/*.md` |

```text
docs/
  README.md                  index of all documentation
  devops-plan.md             this plan
  adr/                       architecture decision records
  architecture/
    overview.md              Azure architecture diagram and component list
    environments.md          staging vs production, hostnames, region, domain
    request-flow.md          browser/app → SWA → API → Postgres
    device-flow.md           ESP32 → IoT Hub → Event Grid → API, and commands back
    security.md              identities, secrets, scanning, threat notes
    cost.md                  monthly cost per resource, how to stop Postgres
  ci-cd/
    pipelines.md             every workflow, triggers, flowcharts
    release-process.md       Gitflow release and hotfix, versioning, changelog
  infra/
    terraform.md             layout, modules, state, how to plan/apply
  runbooks/
    deploy.md  rollback.md  rotate-secrets.md  stop-start-postgres.md
    onboard-device.md  incident.md
```

**ADRs to write**

| ADR | Title |
|---|---|
| 0001 | Record architecture decisions |
| 0002 | Gitflow branching and Conventional Commits |
| 0003 | Public repository |
| 0004 | Azure Container Apps for the API |
| 0005 | Azure Static Web Apps for the Flutter web app |
| 0006 | PostgreSQL Flexible Server, one shared server with a database per environment |
| 0007 | Azure IoT Hub (Free) for the ESP32 nodes, with direct methods and Event Grid |
| 0008 | Terraform layout: modules, platform root, environment roots, remote state |
| 0009 | GitHub OIDC (workload identity federation) instead of stored Azure secrets |
| 0010 | One shared platform for staging and production |
| 0011 | Build once and promote by git tree SHA |
| 0012 | Trivy for dependency, image, IaC and secret scanning |
| 0013 | git-cliff for changelog and release notes |

## Phase 3: application readiness for Azure

| Step | What | Done when |
|---|---|---|
| 3.1 | **Dockerfile** for the API: multi-stage, slim Python base pinned by digest, non-root user, gunicorn, `HEALTHCHECK`, `.dockerignore` | `docker build` works and Trivy shows no fixable HIGH/CRITICAL |
| 3.2 | **Postgres storage** behind the existing `load()` / `save()` (JSONB document with row locking) plus a device-state table; Redis code kept as a fallback until IoT Hub lands | All existing tests pass against a local Postgres container |
| 3.3 | **Configuration per environment** from environment variables; the app refuses to start in staging/production if `SC_SECRET` is the demo default | Starting with the default secret and `SC_ENV=production` fails |
| 3.4 | **CORS allow-list** per environment for the Static Web App origin | Browser calls from the SWA origin succeed, others are refused |
| 3.5 | Flutter web build takes the API URL at build time (`--dart-define=API=...`) | Staging build calls the staging API |
| 3.6 | `/api/health` reports version (tree SHA), environment, database and IoT status | Smoke test can assert on it |

## Phase 4: Terraform

**Layout**

```text
infra/
  bootstrap/            state storage account + container (local state, run once)
  modules/
    naming/             names and tags from project + environment (validation on both)
    log_analytics/      workspace (daily cap) + Application Insights
    container_registry/
    container_apps_env/
    container_app/      app, identity, secrets from Key Vault, scale rules, ingress, custom domain
    postgres_server/    flexible server, firewall, admin password into Key Vault
    postgres_database/
    key_vault/          RBAC mode, purge protection
    static_web_app/
    iot_hub/            hub, shared access policy, Event Grid system topic
    event_grid_subscription/
    dns_zone/ dns_records/
    github_oidc/        Entra app, federated credentials per environment, role assignments
    budget/             consumption budget + email alerts
  platform/             shared resources (state: platform.tfstate)
  envs/
    staging/            per-environment resources (state: staging.tfstate)
    prod/               (state: prod.tfstate)
```

**Best practices applied to every module**

- `versions.tf` pins `required_version` and providers with `~>`; `.terraform.lock.hcl` committed.
- Every variable has `type`, `description` and, where it makes sense, **`validation` blocks**
  (environment in `["staging", "prod"]`, names match Azure naming rules, SKU from an allowed list,
  region from an allowed list, CIDRs valid, budget amount > 0).
- `sensitive = true` on secrets and secret outputs; no secrets in `.tfvars`. Passwords come from
  `random_password` and go straight into Key Vault.
- Names and tags from the `naming` module (`project`, `environment`, `owner`, `managed-by=terraform`).
- `lifecycle { prevent_destroy = true }` on the Postgres server, Key Vault and production database.
- `check` blocks for post-deploy assertions (for example the health endpoint answers).
- `terraform test` (`*.tftest.hcl`) for each module, in plan mode.
- README per module generated by terraform-docs.
- Remote state in Azure Storage with blob-lease locking, one state file per root, access via
  Entra ID (no storage keys).

| Step | What | Done when |
|---|---|---|
| 4.1 | `bootstrap/`: state storage account (versioning, soft delete) | `terraform apply` once, state account exists |
| 4.2 | Modules with validation, tests and READMEs | `terraform test` passes for every module |
| 4.3 | `platform/` root | Plan reviewed, applied once by hand |
| 4.4 | `envs/staging` and `envs/prod` roots | Both plans clean; applied by the pipeline from Phase 6 |
| 4.5 | `github_oidc`: one Entra app per environment, federated credentials for `environment:staging` and `environment:production`, least-privilege roles | A workflow logs in to Azure with no stored secret |
| 4.6 | Pre-commit hooks: `terraform fmt`, `terraform validate`, TFLint (azurerm ruleset), terraform-docs, Trivy config | `pre-commit run --all-files` passes |

## Phase 5: CI pipelines (every pull request)

Each pipeline runs only when its part of the repo changes. Every job has minimal `permissions`,
a timeout and SHA-pinned actions.

*As built (2026-12-18):* one `ci.yml` decides what changed and calls `ci-backend`, `ci-frontend`,
`ci-firmware` and `ci-terraform` as reusable workflows, ending in one `ci-passed` gate. Plain
`paths:` filters would leave required checks waiting forever on pull requests that skip them.
Terraform plans moved to phase 6: resources only exist during test cycles, so there is nothing
to plan against on a pull request. Details: [`docs/ci-cd/pipelines.md`](ci-cd/pipelines.md).

| Workflow | Trigger paths | Jobs |
|---|---|---|
| `conventions.yml` | all PRs | Gitflow branch rules, Conventional Commit title and commits (exists) |
| `ci-backend.yml` | `backend/**`, `requirements*.txt` | ruff lint and format check, pytest with coverage report, Docker build (no push) |
| `ci-frontend.yml` | `app/**` | `flutter analyze`, `flutter test`, `flutter build web` |
| `ci-firmware.yml` | `firmware/**` | `arduino-cli compile` for the ESP32 with `config.example.h` |
| `ci-terraform.yml` | `infra/**` | fmt check, validate, TFLint, `terraform test`, `terraform plan` for staging and prod posted as a PR comment |
| `security-trivy.yml` | all PRs, weekly schedule, pushes to `develop`/`main` | Trivy **fs** (Python and Dart dependency vulnerabilities, secrets), Trivy **config** (Terraform, Dockerfile, workflows), SARIF uploaded to code scanning; fails on HIGH/CRITICAL with a fix available |
| `docs.yml` | `**/*.md` | markdownlint, link check |
| `actions-lint.yml` | `.github/**` | actionlint, zizmor |

Accepted risks go in `.trivyignore` with a reason and an expiry date.

| Step | What | Done when |
|---|---|---|
| 5.1 | Backend, frontend and firmware CI | Green on a test PR |
| 5.2 | Trivy with SARIF upload (CodeQL already runs through GitHub's default setup) | Findings appear in the Security tab |
| 5.3 | Terraform CI with plan comments | A PR touching `infra/` shows both plans |
| 5.4 | Mark all of the above as required checks in the rulesets | A failing check blocks merge |

## Phase 6: CD pipelines (staging and production)

```text
feature/* ──PR──► develop ──push──► build-backend (image tagged by tree SHA) ──► Trivy image scan + SBOM
                                    build-frontend (staging API URL)                    │
                                                                                        ▼
                                                     deploy.yml (environment: staging)
                                                     terraform apply envs/staging
                                                     Container App → new revision at image digest
                                                     Static Web App → upload build
                                                     smoke test /api/health + web page
                                                     on failure: switch traffic back to previous revision

release/x.y.z ──push──► same build + deploy to staging (release candidate)
release/x.y.z ──PR──► main ──merge──► tag vx.y.z + GitHub Release (git-cliff notes, APK)
                                      │
                                      ▼
                       deploy.yml (environment: production)
                       find image by tree SHA (no rebuild; fail if missing)
                       Trivy image re-scan
                       [manual approval: turned on after grading]
                       terraform apply envs/prod, new revision, SWA upload (prod API URL), smoke test, rollback on failure
```

| Workflow | Trigger | Does |
|---|---|---|
| `build-backend.yml` (reusable) | called | Docker build, Trivy image scan (fail on fixable HIGH/CRITICAL), CycloneDX SBOM, build provenance attestation, push to the registry tagged by tree SHA |
| `build-frontend.yml` (reusable) | called | `flutter build web` with the environment's API URL, upload artifact |
| `deploy.yml` (reusable) | called with `environment` | OIDC login, `terraform apply`, Container App revision update by digest, SWA deploy, smoke test, automatic rollback |
| `cd-staging.yml` | push to `develop` or `release/*` | build → deploy staging |
| `cd-production.yml` | tag `v*` on `main` | resolve image by tree SHA → deploy production |
| `release.yml` | merge of `release/*` or `hotfix/*` into `main` | tag, GitHub Release with notes, Android APK, opens the back-merge PR into `develop` |

Every deploy job uses `concurrency: deploy-<env>` (no parallel deploys to one environment) and
records a GitHub deployment, so the environment page shows what runs where.

| Step | What | Done when |
|---|---|---|
| 6.1 | Reusable build workflows | Image in the registry with tree-SHA tag, SBOM and attestation attached |
| 6.2 | `deploy.yml` with smoke test and rollback | A deliberately broken image rolls back by itself on staging |
| 6.3 | `cd-staging.yml` | Merge to `develop` is live on staging within ~10 minutes |
| 6.4 | `release.yml` and `cd-production.yml` | Release `v1.0.0` reaches production with the same digest staging ran |
| 6.5 | Retire Vercel: remove `vercel.json`, `api/index.py`, `scripts/vercel-build.sh`; delete the Vercel project | Nothing deploys from Vercel |

## Phase 7: IoT Hub for the ESP32 nodes

| Step | What | Done when |
|---|---|---|
| 7.1 | IoT Hub transport in `devices.py`: commands as direct methods, reports and connect/disconnect from the Event Grid webhook (with its validation handshake) into Postgres | Tests pass with a fake IoT Hub client |
| 7.2 | Firmware MQTT over TLS behind `USE_IOT_HUB` (HTTP polling kept as the fallback); reports only on change plus a 60 s heartbeat to stay under the Free tier's 8,000 messages a day | Barrier opens from the app through IoT Hub on the bench |
| 7.3 | Device identities per environment (`staging-gate-node-01`, `prod-gate-node-01`) created by the pipeline (`az iot`), keys into Key Vault | `docs/runbooks/onboard-device.md` works end to end |
| 7.4 | Remove the Redis transport and `redisenv.py` | No Upstash references left |

## Phase 8: architecture diagrams and flowcharts

All diagrams are **Mermaid inside Markdown** (versioned, rendered by GitHub). The Azure
architecture is also drawn in draw.io with official Azure icons and exported to SVG for the report.

| Diagram | Lives in |
|---|---|
| Azure architecture (shared platform + both environments) | `architecture/overview.md` (+ `overview.drawio`, `overview.svg`) |
| Request flow (browser and app → SWA → API → Postgres) | `architecture/request-flow.md` |
| Device flow (ESP32 → IoT Hub → Event Grid → API; direct method back) | `architecture/device-flow.md` |
| Identity and secrets (OIDC, managed identities, Key Vault) | `architecture/security.md` |
| Gitflow branching (gitGraph) | `ci-cd/release-process.md` |
| CI flow per component | `ci-cd/pipelines.md` |
| CD staging and production with promotion | `ci-cd/pipelines.md` |
| Release and hotfix sequence | `ci-cd/release-process.md` |
| Terraform roots, modules and state | `infra/terraform.md` |
| Security scanning flow (where Trivy, CodeQL, Dependabot run) | `architecture/security.md` |
| Data model (from `finalErd.drawio`) | `architecture/overview.md` |

## Phase 9: final documentation and handover

| Step | What | Done when |
|---|---|---|
| 9.1 | Runbooks: deploy, rollback, rotate secrets, stop/start Postgres, onboard a device, incident | Each one tried once and marked as tested |
| 9.2 | README rewrite: what it is, architecture picture, local run, links to docs | README reviewed |
| 9.3 | Cost page with real numbers from Azure Cost Management after one week | `architecture/cost.md` updated |
| 9.4 | **After grading:** turn on required approvals (1), code-owner review, production reviewers with self-review prevention (D6) | Ruleset and environment show the reviewer rules active |

## Order and dependencies

```text
Phase 0 ─► Phase 1 ─► Phase 2 ─┬─► Phase 3 ─► Phase 4 ─► Phase 5 ─► Phase 6 ─► Phase 7
                               └─► ADRs keep being added as each phase lands
Phase 8 diagrams are drawn alongside Phases 4–7 and finished after Phase 7.
Phase 9 last; step 9.4 after the project is graded.
```
