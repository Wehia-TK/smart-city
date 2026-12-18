# Smart Compound

IoT system for managing a residential compound. Graduation project, Computer Engineering, AASTMT (class of 2027).

This repo currently holds the **software demo**: a Flutter app (resident app, security console and management dashboard in one), interactive 3D views of the compound and apartments, and a Flask demo backend. The ESP32 nodes and Azure IoT Hub integration follow the plan in [`docs/`](docs).

## What's in it

| Path | Contents |
|---|---|
| `app/` | Flutter app (web + Android). 3D scenes, QR scanner and sound effects live in `app/web/`. |
| `backend/demo_server/` | Flask demo API: residents, visitor/ride passes, deliveries, gate scanning, unit control, court booking, clubhouse memberships. |
| `api/index.py`, `vercel.json` | Vercel deployment (static app + Python function). |
| `docs/` | System design, build plan, demo guide. |

## Run locally

Requires Python 3.10+ with Flask, and Flutter 3.47.

```bash
cd app && flutter build web --release && cd ..
python backend/demo_server/app.py
```

Open `http://localhost:5000` on the laptop. Phones on the same WiFi use the address the server prints. On Windows, `start-demo.bat` does both steps. Demo accounts are one-tap buttons on the login screen.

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
