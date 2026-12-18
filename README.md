# Smart Compound

[![CI](https://github.com/Wehia-TK/smart-city/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/Wehia-TK/smart-city/actions/workflows/ci.yml)
[![Security (Trivy)](https://github.com/Wehia-TK/smart-city/actions/workflows/security-trivy.yml/badge.svg?branch=develop)](https://github.com/Wehia-TK/smart-city/actions/workflows/security-trivy.yml)
[![CD staging](https://github.com/Wehia-TK/smart-city/actions/workflows/cd-staging.yml/badge.svg?branch=develop)](https://github.com/Wehia-TK/smart-city/actions/workflows/cd-staging.yml)

An IoT system for running a residential compound: residents manage their household, visitors,
parking, bills and bookings from one app; security staff scan QR codes at the gate; management
sees the whole compound; and ESP32 nodes lift the barriers and report which parking spots are
taken.

Graduation project, Computer Engineering, AASTMT (class of 2027).

- **App:** one Flutter app (web and Android) with three faces: resident app, security console and
  management dashboard, plus interactive 3D views of the compound and the apartments.
- **API:** Flask, in a container, backed by PostgreSQL.
- **Devices:** an ESP32 access node for the main gate and the gated P1 lot, connected through Azure
  IoT Hub (or plain HTTP polling for the laptop demo).
- **Cloud:** Azure, written in Terraform, deployed by GitHub Actions through staging to
  production; created only when something is tested and destroyed afterwards.

## Contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Run it locally](#run-it-locally)
- [Configuration](#configuration)
- [Tests and checks](#tests-and-checks)
- [The ESP32 access node](#the-esp32-access-node)
- [API](#api)
- [Azure](#azure)
- [CI/CD](#cicd)
- [Security](#security)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Status](#status)

## What it does

| Who | Can |
|---|---|
| **Resident (owner)** | Sign in; see the household; add family members; invite visitors and order Uber/Careem ride passes with QR codes; reserve a spot in the gated P1 lot (with a QR for the gate); book padel courts and the football pitch; join the clubhouse; pay service charges and bills; report maintenance and rate the visit; approve or reject deliveries at the gate; control and monitor the home (energy, devices); see announcements and alerts |
| **Resident (family member)** | The same, within what the owner allows (no visitor invitations) |
| **Security** | Scan QR codes at the main gate, the P1 lot and the clubhouse; see the decision and why; open the gate by hand with a reason; see the live gate log and the parking state; handle deliveries; raise and resolve alerts |
| **Management** | Overview of the compound; units and residents; billing; facilities and bookings; maintenance queue; announcements and alerts; analytics; settings such as the visitor invitation limit |
| **ESP32 access node** | Lifts the main gate and P1 barriers when a scan is granted; keeps an arm up while a car is under it; lifts for cars leaving; senses the four P1 spots and shows each one red or green; reports barrier faults |

Every QR code is signed (HMAC-SHA256) and expires; passes can be single use; a denied scan says
why. The parking screen shows P1 from the real sensors while the node is online, and falls back to
reservations when it is not. P3 and the environment readings are simulated for the demo.

## Architecture

```mermaid
flowchart LR
  subgraph clients["Clients"]
    web[Browser]
    android[Android app]
    node[ESP32 access node]
  end

  subgraph env["Per environment: staging / production"]
    swa["Static Web App<br/>Flutter web build"]
    api["Container App<br/>Flask API"]
    kv[(Key Vault)]
  end

  subgraph platform["Shared platform"]
    pg[(PostgreSQL<br/>one database per env)]
    iot[IoT Hub F1]
    eg[Event Grid]
    acr[(Container Registry)]
    log[Log Analytics]
  end

  web --> swa
  web & android -->|HTTPS| api
  node <-->|MQTT over TLS| iot
  iot --> eg -->|device events| api
  api -->|direct method: open barrier| iot
  api --> pg
  api -. secrets .-> kv
  acr -. image .-> api
  api -. logs .-> log
```

More detail, each with diagrams:

- [Azure architecture and data model](docs/architecture/overview.md)
- [Request flow](docs/architecture/request-flow.md): sign-in and a gate scan end to end
- [Device flow](docs/architecture/device-flow.md): reports, commands, online/offline rules
- [Security](docs/architecture/security.md): identities, secrets, scanning, threats
- [Environments](docs/architecture/environments.md) and [cost](docs/architecture/cost.md)
- [Decisions (ADRs)](docs/adr/README.md): why each piece was chosen

## Repository layout

| Path | What is there |
|---|---|
| [`app/`](app/) | Flutter app (web + Android). `lib/screens/` has the resident, security and admin shells; `web/three/` the 3D compound and apartment scenes; `web/` also holds the QR scanner and sound effects |
| [`backend/demo_server/`](backend/demo_server/) | Flask API: `app.py` (routes), `config.py` (environment checks), `store.py` (file, Redis or PostgreSQL storage), `devices.py` and `iothub.py` (the channel to the ESP32 nodes), `seed.py` (demo data), `tests/` |
| [`backend/Dockerfile`](backend/Dockerfile) | The API image: multi-stage, non-root, gunicorn, health check |
| [`backend/tools/device_simulator.py`](backend/tools/device_simulator.py) | Pretends to be the ESP32 on IoT Hub, for testing without hardware |
| [`firmware/compound-node/`](firmware/compound-node/) | ESP32 sketch for the access node: barriers, spot sensors and LEDs, HTTP polling or IoT Hub |
| [`hardware/`](hardware/) | KiCad schematics and PCB for the nodes |
| [`infra/`](infra/) | Terraform: `bootstrap/` (state), `platform/` (shared), `envs/staging`, `envs/prod`, `modules/` |
| [`scripts/`](scripts/) | `azure-up.ps1` / `azure-down.ps1` (a whole Azure test cycle), `iot-device.ps1` (device identities) |
| [`.github/`](.github/) | Workflows, Dependabot, issue and pull request templates, CODEOWNERS |
| [`docs/`](docs/README.md) | System design, DevOps plan, ADRs, architecture, CI/CD, Terraform, runbooks, demo guide |
| `api/index.py`, `vercel.json` | The Vercel deployment, still the always-on demo |

## Run it locally

### Quick start (Windows)

Needs Python 3.13 and Flutter 3.50 on the PATH.

```powershell
pip install -r requirements.txt
.\start-demo.bat
```

It builds the web app the first time, then starts the server. Open `http://localhost:5000` on the
laptop; phones on the same WiFi use the address the server prints (the resident app works best on a
phone, the security console on the laptop because of the camera). The login screen has one-tap
demo accounts:

| Account | Role |
|---|---|
| `omar@demo.sc` | Owner, unit C-302 (has a clubhouse membership and family) |
| `nour@demo.sc` | Family member in C-302 |
| `hana@demo.sc` | Owner of villa V-03 |
| `gate@demo.sc` | Security guard |
| `admin@demo.sc` | Management |

The password for every demo account is `demo123`. **Reset demo data** on the login screen puts
everything back.

### By hand (any OS)

```bash
pip install -r requirements.txt
cd app && flutter build web --release && cd ..
python backend/demo_server/app.py
```

Data is kept in `backend/demo_server/data.json`. For Flutter development with hot reload, run the
server and `flutter run -d chrome --dart-define=API=http://localhost:5000` in `app/`.

### The API in Docker with PostgreSQL

The same image runs in staging and production.

```bash
docker network create sc-net
docker run -d --name sc-pg --network sc-net -e POSTGRES_PASSWORD=dev postgres:17-alpine
docker build -f backend/Dockerfile --build-arg SC_VERSION=$(git rev-parse HEAD^{tree}) -t smart-compound-api .
docker run --rm --network sc-net -p 8000:8000 \
  -e DATABASE_URL=postgresql://postgres:dev@sc-pg:5432/postgres \
  smart-compound-api
curl http://localhost:8000/api/health
```

The web app is served separately here: `flutter run -d chrome --dart-define=API=http://localhost:8000`.

## Configuration

All configuration is environment variables. In Azure they come from Terraform and Key Vault.

| Variable | Default | Purpose |
|---|---|---|
| `SC_ENV` | `development` | `development`, `staging` or `production` |
| `SC_SECRET` | demo value | Signs login tokens and QR codes. **Required** outside development: at least 32 characters, never the demo value, or the server refuses to start |
| `SC_CORS_ORIGINS` | `*` in development | Comma-separated web origins allowed to call the API. **Required** outside development; `*` is refused there |
| `DATABASE_URL` | unset | PostgreSQL connection string. Without it: Upstash Redis if configured, else a local JSON file |
| `SC_DB_POOL_SIZE` | `10` | PostgreSQL connections per container |
| `KV_REST_API_URL`, `KV_REST_API_TOKEN` | unset | Upstash Redis (the Vercel deployment) |
| `SC_DATA` | `backend/demo_server/data.json` | JSON file used when there is no database |
| `SC_DEVICE_KEYS` | unset | `device=key,...` for ESP32 nodes polling over HTTP. The demo key only works on a local development server |
| `SC_IOTHUB_CONNECTION_STRING` | unset | IoT Hub service connection string; turns on IoT Hub for the nodes |
| `SC_IOTHUB_DEVICE_PREFIX` | empty | This environment's device id prefix on the shared hub (`staging`, `prod`) |
| `SC_EVENTGRID_KEY` | unset | Key Event Grid must send to `/api/iot/events` |
| `SC_VERSION` | `dev` | Build identifier shown by `/api/health`; images are built with the git tree SHA |
| `GUNICORN_THREADS` | `8` | Threads per container (one gunicorn worker; scale with replicas) |

## Tests and checks

Everything below also runs in CI on every pull request.

```bash
# backend: lint, format, tests
pip install -r requirements.txt -r requirements-dev.txt ruff
ruff check backend && ruff format --check backend
python -m pytest backend/demo_server/tests

# with PostgreSQL (the database tests are skipped without it)
docker run -d -e POSTGRES_PASSWORD=test -p 5433:5432 postgres:17-alpine
SC_TEST_DATABASE_URL=postgresql://postgres:test@localhost:5433/postgres python -m pytest backend/demo_server/tests

# Flutter
cd app && flutter analyze && flutter test && cd ..

# Terraform (from infra/)
terraform fmt -recursive -check
tflint --init && tflint --recursive
cd modules/app_environment && terraform init -backend=false && terraform test

# security
trivy fs --scanners vuln,secret --ignore-unfixed --severity HIGH,CRITICAL .
trivy config --ignorefile .trivyignore .
```

The backend has about 130 tests (fake IoT Hub included), the Terraform modules 20 test runs with
mocked providers, and CI compiles the firmware twice (HTTP polling and IoT Hub).

## The ESP32 access node

One ESP32 runs the main gate and the P1 lot: two servo barriers, each with an optional "car under
the arm" interlock and exit sensor, and four spot sensors with red/green LEDs. Wiring, parts and
bench checks are in [`firmware/compound-node/README.md`](firmware/compound-node/README.md) and the
[hardware BOM](docs/hardware-bom.md).

1. Arduino IDE or `arduino-cli` with the ESP32 core **3.3.x**, board *ESP32 Dev Module*.
2. Libraries: ESP32Servo 3.2.1, ArduinoJson 7.4.3, and PubSubClient 2.8 for IoT Hub.
3. Copy `config.example.h` to `config.h` (git-ignored) and fill in WiFi and:
   - **HTTP polling** (laptop demo, Vercel): `SERVER_URL`, `DEVICE_ID`, `DEVICE_KEY`;
   - **IoT Hub** (Azure): `USE_IOT_HUB 1` and the host, device id and key from
     `scripts/iot-device.ps1`.
4. Upload and open the serial monitor at 115200.

No board? `backend/tools/device_simulator.py` speaks the same IoT Hub protocol:

```powershell
pip install -r backend/tools/requirements.txt
python backend/tools/device_simulator.py --connection-string "<device connection string>" --flip-every 20
```

See [onboard a device](docs/runbooks/onboard-device.md) and the [device flow](docs/architecture/device-flow.md).

## API

All routes are under `/api`, JSON in and out, `Authorization: Bearer <token>` after
`POST /api/login`. The main groups:

| Area | Routes |
|---|---|
| Session | `POST /login`, `GET /me`, `GET /health` |
| Household | `GET /unit`, `POST/DELETE /unit/members`, `GET/POST /home`, `GET /energy`, `GET /env` |
| Visitors and rides | `GET/POST /passes`, `DELETE /passes/<id>`, `GET /passes/<id>/qr`, `GET /qr/member/<uid>` |
| Gate | `POST /gate/scan`, `POST /gate/open`, `GET /gate/events`, `GET /gate/live`, `GET /gate/pass/<id>` |
| Parking | `GET /parking`, `GET/POST /parking/reservations`, `DELETE /parking/reservations/<id>`, `GET /parking/reservations/<id>/qr` |
| Deliveries | `GET/POST /deliveries`, `POST /deliveries/<id>/respond` |
| Facilities | `GET /facilities`, `GET /facilities/<id>/slots`, `GET/POST /bookings`, `DELETE /bookings/<id>` |
| Clubhouse | `GET /memberships/plans`, `GET/POST /memberships`, `POST /memberships/<id>/autorenew` |
| Billing | `GET /billing`, `POST /billing/pay` |
| Maintenance | `GET /maintenance/meta`, `GET/POST /maintenance`, `POST /maintenance/<id>/cancel`, `POST /maintenance/<id>/rate` |
| Community | `GET /announcements`, `GET /notifications`, `GET /alerts/active`, `POST /alerts/<id>/safe` |
| Management | `/admin/overview`, `/admin/units`, `/admin/billing`, `/admin/facilities`, `/admin/analytics`, `/admin/maintenance/<id>`, `/admin/announcements`, `/admin/alerts`, `/admin/settings` |
| Devices | `GET /device/<id>/poll`, `POST /device/<id>/ack` (HTTP polling, `X-Device-Key`); `POST /iot/events` (Event Grid, `?key=`) |
| Demo | `GET /demo/accounts`, `POST /demo/reset` |

`GET /api/health` reports the version (git tree SHA), environment, storage, database state and the
device transport (`memory`, `redis`, `postgres` or `iothub`).

## Azure

Azure resources are created only to test something and destroyed straight afterwards, to keep the
cost near zero ([cost](docs/architecture/cost.md)). One shared platform (PostgreSQL, IoT Hub,
registry, Container Apps environment, logs) hosts a staging and a production environment, in North
Europe. Everything is Terraform with remote state, validation, tests and linting
([Terraform docs](docs/infra/terraform.md)).

A whole test cycle:

```powershell
az login
./scripts/azure-up.ps1     # state storage + platform, GitHub secrets, staging device, deploy staging
# ... test: the web and API URLs are in the "CD staging" run summary ...
./scripts/azure-down.ps1   # disable deploys, destroy prod, staging and the platform
```

`azure-up.ps1` costs money from the moment it runs; `azure-down.ps1` ends with a check that no
`rg-sc-*` resource group is left.

## CI/CD

```mermaid
flowchart LR
  pr([pull request]) --> checks["conventions · ci-passed · trivy<br/>(required)"]
  checks --> dev([merge into develop])
  dev --> stg["CD staging<br/>build once, scan, SBOM,<br/>deploy, smoke test, roll back"]
  stg --> rel([release/x.y.z merged into main])
  rel --> tag["release.yml<br/>tag vx.y.z + release notes"]
  tag --> prd["CD production<br/>same image by tree SHA,<br/>re-scan, deploy, smoke test"]
```

| Workflow | Does |
|---|---|
| `ci.yml` | Works out what changed and runs the backend (ruff, pytest with PostgreSQL, Docker build + Trivy), frontend (analyze, test, build), firmware (compile twice) and Terraform (fmt, validate, TFLint, tests) pipelines; `ci-passed` gates them |
| `security-trivy.yml` | Dependency, secret and IaC scanning on every PR and weekly; results in the Security tab |
| `conventions.yml` | Gitflow branch rules and Conventional Commits |
| `cd-staging.yml`, `cd-production.yml`, `deploy.yml` | Build once per git tree, promote the same image to production ([ADR 0011](docs/adr/0011-build-once-promote-by-tree-sha.md)) |
| `release.yml` | Tags releases with notes from git-cliff and starts the production deploy |
| `docs.yml`, `actions-lint.yml` | markdownlint and link checks; actionlint and zizmor for the workflows |

Details: [pipelines](docs/ci-cd/pipelines.md) and [release process](docs/ci-cd/release-process.md).

## Security

- No long-lived credentials: GitHub Actions signs in to Azure with OIDC per GitHub environment;
  the API uses a managed identity; every secret is generated by Terraform into Key Vault.
- Each environment has its own database login, Key Vault and device prefix.
- The API refuses to start in staging or production with demo secrets or open CORS.
- QR codes are signed and expire; Event Grid and device requests carry keys; untrusted device
  reports are filtered to what that node owns.
- CodeQL, Trivy (dependencies, secrets, IaC, images), Dependabot, secret scanning with push
  protection, SHA-pinned actions, read-only default token, protected `main` and `develop`.

Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md). More:
[security architecture](docs/architecture/security.md).

## Documentation

| Start with | For |
|---|---|
| [docs/README.md](docs/README.md) | The index of everything |
| [System design](docs/system-design.md) | Scope, devices, messaging, access control, data model |
| [DevOps plan](docs/devops-plan.md) | The phases this repository went through, with progress |
| [Demo guide](docs/demo-guide.md) | Running the demo for an audience |
| [Runbooks](docs/runbooks/README.md) | Deploy, roll back, rotate secrets, stop PostgreSQL, onboard a device, incidents |
| [ADRs](docs/adr/README.md) | Every significant decision and its trade-offs |

## Contributing

Gitflow (`feature/*` into `develop`, `release/*` and `hotfix/*` into `main`) with Conventional
Commits. Run `git config core.hooksPath .githooks` once to check commit messages locally. Pull
requests need the `conventions`, `ci-passed` and `trivy` checks. Everything is in
[CONTRIBUTING.md](CONTRIBUTING.md).

## Status

| Area | State |
|---|---|
| App, API, demo data | Working; demo on Vercel |
| PostgreSQL, Docker image | Working, tested in CI |
| Terraform, CI, CD | Written and checked; Azure created only during test cycles |
| IoT Hub | API, Terraform, firmware and simulator written and tested; first run on the board pending |
| ESP32 access node over HTTP | Barrier link working end to end on the hosted app; sensors and LEDs pending the bench test |
| After grading | Required reviews and production reviewers turn on (plan step 9.4) |

The demo backend simulates the open lots, environment readings and payments, and sends no real SMS.
