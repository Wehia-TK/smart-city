# Smart Compound

IoT system for managing a residential compound. Graduation project, Computer Engineering, AASTMT (class of 2027).

This repo currently holds the **software demo**: a Flutter app (resident app, security console and management dashboard in one), interactive 3D views of the compound and apartments, and a Flask demo backend. The ESP32 nodes and Azure IoT Hub integration follow the plan in [`docs/`](docs).

## What's in it

| Path | Contents |
|---|---|
| `app/` | Flutter app (web + Android). 3D scenes, QR scanner and sound effects live in `app/web/`. |
| `backend/demo_server/` | Flask demo API: residents, visitor/ride passes, deliveries, gate scanning, unit control, court booking, clubhouse memberships. |
| `backend/Dockerfile` | Container image of the API for Azure Container Apps. |
| `api/index.py`, `vercel.json` | Vercel deployment (static app + Python function), until the move to Azure is finished. |
| `docs/` | System design, DevOps plan, ADRs, architecture, demo guide. See [`docs/README.md`](docs/README.md). |

## Run locally

Requires Python 3.10+ (`pip install -r requirements.txt`) and Flutter 3.47.

```bash
cd app && flutter build web --release && cd ..
python backend/demo_server/app.py
```

Open `http://localhost:5000` on the laptop. Phones on the same WiFi use the address the server prints. On Windows, `start-demo.bat` does both steps. Demo accounts are one-tap buttons on the login screen.

### Run the API in Docker with PostgreSQL

The same image runs in staging and production on Azure Container Apps.

```bash
docker network create sc-net
docker run -d --name sc-pg --network sc-net -e POSTGRES_PASSWORD=dev postgres:17-alpine
docker build -f backend/Dockerfile --build-arg SC_VERSION=$(git rev-parse HEAD^{tree}) -t smart-compound-api .
docker run --rm --network sc-net -p 8000:8000 \
  -e DATABASE_URL=postgresql://postgres:dev@sc-pg:5432/postgres \
  smart-compound-api
curl http://localhost:8000/api/health
```

The web app is served separately in this setup: run `flutter run -d chrome --dart-define=API=http://localhost:8000` in `app/`, or build it with `flutter build web --dart-define=API=<api url>`.

### Configuration

| Variable | Default | Purpose |
|---|---|---|
| `SC_ENV` | `development` | `development`, `staging` or `production` |
| `SC_SECRET` | demo value | Signs login tokens and QR codes. **Required** outside development: at least 32 characters, never the demo value, or the server refuses to start |
| `SC_CORS_ORIGINS` | `*` in development | Comma-separated web origins allowed to call the API. **Required** outside development; `*` is refused there |
| `DATABASE_URL` | unset | PostgreSQL connection string. Without it the server uses Upstash Redis (if configured) or a local JSON file |
| `SC_DEVICE_KEYS` | unset | `device=key,...` for the ESP32 nodes. The demo key only works on a local development server |
| `SC_VERSION` | `dev` | Build identifier shown by `/api/health`; the image is built with the git tree SHA |
| `GUNICORN_THREADS` | `8` | Threads per container (the image runs one gunicorn worker; scale with replicas) |

### Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
cd backend/demo_server && pytest
```

The PostgreSQL tests run when `SC_TEST_DATABASE_URL` points at a database, for example
`postgresql://postgres:test@localhost:5433/postgres` with `docker run -d -e POSTGRES_PASSWORD=test -p 5433:5432 postgres:17-alpine`.

## Deploy to Vercel

1. Import this GitHub repo in Vercel. The settings come from `vercel.json`: the build script installs Flutter and builds the web app, and `/api/*` runs the Flask backend as a Python function.
2. **Recommended:** add the free **Upstash Redis** integration from the Vercel Marketplace and connect it to the project. It provides the `KV_REST_API_URL` and `KV_REST_API_TOKEN` variables the backend uses to share data between serverless instances. Without it, data lives in `/tmp` and resets whenever Vercel starts a fresh instance.
3. Set `SC_SECRET` to a long random string. It signs login tokens and QR codes.
4. Redeploy. Every push to `main` deploys automatically.

The first build takes a few minutes while Flutter downloads.

## Contributing

Branches follow Gitflow (`feature/*` into `develop`, releases and hotfixes into `main`) and commit
messages follow Conventional Commits. See [`CONTRIBUTING.md`](CONTRIBUTING.md), and run
`git config core.hooksPath .githooks` once to turn on the commit-message check.

## Note

The demo backend is for demonstrations: simulated parking and environment data, simulated payments, and no real SMS. The production design (PostgreSQL, Azure IoT Hub, JWT roles) is in [`docs/system-design.md`](docs/system-design.md).
