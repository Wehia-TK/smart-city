# Request flow

How a request from the web or Android app reaches the database, using the most important flow:
a resident's QR code scanned at the main gate.

## Loading the app and signing in

```mermaid
sequenceDiagram
  autonumber
  actor R as Resident
  participant SWA as Static Web App
  participant API as Container App (Flask + gunicorn)
  participant KV as Key Vault
  participant PG as PostgreSQL

  R->>SWA: GET https://<web host>/
  SWA-->>R: Flutter web build (API URL compiled in)
  R->>API: POST /api/login {email, password}
  Note over API,KV: At start-up the app read SC_SECRET and<br/>DATABASE_URL through its managed identity
  API->>PG: SELECT document FOR UPDATE (one transaction per request)
  PG-->>API: JSONB document
  API-->>R: {token, user} (token signed with SC_SECRET)
  R->>API: GET /api/me (Authorization: Bearer token), Origin checked against SC_CORS_ORIGINS
  API-->>R: profile, unit, role
```

## A QR code at the gate

```mermaid
sequenceDiagram
  autonumber
  actor G as Guard (security console)
  participant API as API
  participant PG as PostgreSQL
  participant Hub as IoT Hub
  participant Node as ESP32 access node

  G->>API: POST /api/gate/scan {token, location: "P1"}
  API->>API: verify the QR's HMAC signature and expiry
  API->>PG: load + lock the document
  API->>API: decide: resident, pass or reservation valid here and now?
  API->>PG: save gate event (and reservation entry)
  alt granted
    API->>Hub: direct method "barrier" {target: "barrier-P1", action: "open", hold_s: 5}
    Hub->>Node: MQTT $iothub/methods/POST/barrier
    Node-->>Hub: 200 {"ok": true} after the arm lifts
    Hub-->>API: 200
    API-->>G: {decision: granted, barrier: queued}
  else denied
    API-->>G: {decision: denied, reason}
  end
```

If the node is not connected to IoT Hub, the command waits in `device_command` for the node's
next HTTP poll (fallback), and expires after 10 seconds so a barrier never opens late.

## Why one document

The demo keeps the compound's data in one JSONB document, locked per write request (`SELECT … FOR
UPDATE`). It keeps the Flask code simple and is fast enough for one compound; replicas stay
consistent because every write reloads under the lock. Device traffic uses its own tables so node
reports never contend for that lock ([ADR 0006](../adr/0006-postgresql-flexible-server-shared.md)).
