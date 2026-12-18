# Pipelines

Every workflow lives in [`.github/workflows/`](../../.github/workflows/). All of them:

- start with a read-only `GITHUB_TOKEN` and ask for more only per job (`security-events: write`
  for Trivy's SARIF upload);
- pin every action to a full commit SHA, with the version in a comment (Dependabot updates both);
- check out without persisting credentials, and set `timeout-minutes` on every job;
- are linted by actionlint and audited by zizmor.

## Pull requests and pushes

```mermaid
flowchart LR
  pr([pull request / push to develop or main]) --> conv[conventions]
  pr --> trivy[security-trivy: trivy]
  pr --> ci[ci.yml: changes]
  ci -->|backend/, requirements, ruff.toml| be[ci-backend<br/>ruff · pytest + PostgreSQL · image build, smoke test, Trivy image]
  ci -->|app/| fe[ci-frontend<br/>analyze · test · build web]
  ci -->|firmware/| fw[ci-firmware<br/>arduino-cli compile ESP32]
  ci -->|infra/| tf[ci-terraform<br/>fmt · validate · TFLint · terraform test]
  be & fe & fw & tf --> gate{{ci-passed}}
  pr -->|Markdown| docs[docs]
  pr -->|.github/| al[actions-lint]
```

| Workflow | Runs on | Jobs |
|---|---|---|
| `ci.yml` | every pull request, pushes to `develop`/`main`, manual | `changes` works out which parts changed and calls the matching pipelines below; `ci-passed` fails if any of them failed |
| `ci-backend.yml` | called by `ci.yml` | `ruff` (lint and format check, rules in `ruff.toml`); `pytest` against a PostgreSQL 17 service with a coverage summary; `docker image`: build, smoke test of `/api/health`, Trivy image scan |
| `ci-frontend.yml` | called by `ci.yml` | `flutter pub get --enforce-lockfile`, `flutter analyze`, `flutter test --coverage`, `flutter build web --release` on Flutter 3.50.3 |
| `ci-firmware.yml` | called by `ci.yml` | ESP32 core 3.3.13, ESP32Servo 3.2.1, ArduinoJson 7.4.3; compiles `compound-node` with `config.example.h` |
| `ci-terraform.yml` | called by `ci.yml` | `terraform fmt`, `validate` for every root, TFLint, `terraform test` for every module with tests |
| `security-trivy.yml` | every pull request, pushes to `develop`/`main`, Mondays | Trivy `fs` (dependency vulnerabilities, secrets) and `config` (Terraform, Dockerfile); all findings to the Security tab; fails on HIGH/CRITICAL with a fix available |
| `conventions.yml` | every pull request | Gitflow branch targets, Conventional Commit title and commits |
| `docs.yml` | Markdown changes | markdownlint, internal link check |
| `actions-lint.yml` | `.github/` changes | actionlint, zizmor |
| `release.yml` | `release/*` or `hotfix/*` merged into `main` | tag and GitHub Release with git-cliff notes |

### Why one `ci.yml` instead of path filters

A required check whose workflow was skipped by a `paths:` filter never reports, so GitHub waits for
it forever and the pull request cannot merge. `ci.yml` always runs: it skips the pipelines that
are not needed, and skipped jobs count as passed for `ci-passed`, the single required CI check.

### Required checks

The rulesets for `main` and `develop` require:

| Check | From |
|---|---|
| `conventions` | `conventions.yml` |
| `ci-passed` | `ci.yml` |
| `trivy` | `security-trivy.yml` |

### Terraform plans

There is no `terraform plan` on pull requests. The Azure resources exist only during a test and
are destroyed afterwards ([Terraform: test cycle](../infra/terraform.md)), so there is no state to
plan against and every plan would show the full environment being created. Plans run as part of
the deploy pipeline (phase 6) right before an apply.

## Deployments

```mermaid
flowchart LR
  push([push to develop / release/*]) --> b["build-backend<br/>image tagged by tree SHA<br/>Trivy · SBOM"]
  b --> up{AZURE_DEPLOY_ENABLED?}
  up -->|no| stop[summary: built, not deployed]
  up -->|yes| p["push + provenance attestation"] --> ds
  subgraph ds["deploy.yml: staging"]
    direction TB
    tf["terraform plan + apply<br/>envs/staging"] --> web["build-frontend<br/>with the staging API URL"]
    web --> roll["roll out image by digest"] --> smoke{"/api/health reports<br/>the tree SHA?"}
    smoke -->|no| rb["roll back to the previous image"]
    smoke -->|yes| swa["upload web app, smoke test"]
  end
  tag([release.yml tags vx.y.z]) --> find["cd-production: find image<br/>by the tag's tree SHA"]
  find -->|missing| fail[stop: staging never ran it]
  find -->|found| rescan["Trivy re-scan"] --> dp["deploy.yml: Production<br/>(same steps)"]
```

| Workflow | Runs on | Does |
|---|---|---|
| `cd-staging.yml` | push to `develop` or `release/**`, manual | `build-backend.yml` (image tagged by tree SHA, Trivy scan, CycloneDX SBOM; push and provenance attestation while Azure is up), then `deploy.yml` for `staging` |
| `cd-production.yml` | started by `release.yml` on the new tag, or by hand on a tag | finds the image staging ran by tree SHA (no rebuild, fails if missing), re-scans it, `deploy.yml` for `Production` |
| `deploy.yml` | called | OIDC login, opens the database firewall for the runner, `terraform plan` + `apply` for the environment root, builds the web app against its API (`build-frontend.yml`), rolls out the image by digest, smoke tests `/api/health` (must report the tree SHA) and rolls back to the previous image on failure, uploads the web app and smoke tests it |

Azure only exists during test cycles, so pushes and deploys run only while the repository
variable `AZURE_DEPLOY_ENABLED` is `true` (set by `scripts/azure-up.ps1`, cleared by
`scripts/azure-down.ps1`). Otherwise the build, scan and SBOM still run and the summary says
nothing was deployed. Every deploy uses `concurrency: deploy-<environment>`.

## Local equivalents

```powershell
ruff check backend; ruff format --check backend
python -m pytest backend/demo_server/tests
cd app; flutter analyze; flutter test; cd ..
trivy fs --scanners vuln,secret --ignore-unfixed --severity HIGH,CRITICAL .
```
