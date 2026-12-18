# Azure architecture

Smart Compound runs on one **shared platform** that hosts two **environments**, staging and
production, in North Europe ([ADR 0010](../adr/0010-shared-platform-for-staging-and-production.md)).
Everything is created by Terraform ([`infra/`](../../infra/), [Terraform docs](../infra/terraform.md))
and exists only during test cycles: `scripts/azure-up.ps1` creates it and
`scripts/azure-down.ps1` removes it.

## Resources

```mermaid
flowchart TB
  subgraph clients["Clients"]
    browser["Browser<br/>(resident app, security console,<br/>management dashboard)"]
    android["Android app"]
    node["ESP32 access node<br/>(gate + P1 barriers, P1 spots)"]
  end

  subgraph github["GitHub"]
    actions["GitHub Actions<br/>CI · CD staging · CD production"]
  end

  subgraph platform["rg-sc-platform-neu · shared platform"]
    acr[("Container Registry<br/>acrscplatformneu… (Basic)")]
    cae["Container Apps environment<br/>cae-sc-platform-neu (consumption)"]
    pg[("PostgreSQL Flexible Server<br/>psql-sc-platform-neu-… (B1ms, v17)")]
    iot["IoT Hub (F1)<br/>iot-sc-platform-neu-…"]
    egt["Event Grid system topic<br/>iot-…-events"]
    kvp["Key Vault (platform)<br/>PostgreSQL admin password"]
    log["Log Analytics + Application Insights<br/>0.5 GB/day cap"]
    budget["Budget: $50/month<br/>emails subscription Owners"]
  end

  subgraph staging["rg-sc-staging-neu · staging"]
    swa_s["Static Web App (Free)<br/>stapp-sc-web-staging"]
    ca_s["Container App<br/>ca-sc-api-staging<br/>0–2 replicas"]
    kv_s["Key Vault<br/>kv-sc-stg-neu-…"]
    id_s["Managed identity<br/>id-sc-api-staging"]
  end

  subgraph prod["rg-sc-prod-neu · production"]
    swa_p["Static Web App (Free)<br/>stapp-sc-web-prod"]
    ca_p["Container App<br/>ca-sc-api-prod<br/>1–2 replicas"]
    kv_p["Key Vault<br/>kv-sc-prd-neu-…"]
    id_p["Managed identity<br/>id-sc-api-prod"]
  end

  browser --> swa_s & swa_p
  browser & android --> ca_s & ca_p
  node <-->|"MQTT over TLS<br/>reports · direct methods"| iot
  iot --> egt
  egt -->|"webhook, devices/staging-*"| ca_s
  egt -->|"webhook, devices/prod-*"| ca_p
  ca_s & ca_p -->|"direct method 'barrier'"| iot
  ca_s -->|"database sc_staging"| pg
  ca_p -->|"database sc_prod"| pg
  ca_s & ca_p --- cae
  cae -. logs .-> log
  id_s -. "AcrPull · Secrets User" .-> acr & kv_s
  id_p -. "AcrPull · Secrets User" .-> acr & kv_p
  ca_s -. runs as .-> id_s
  ca_p -. runs as .-> id_p
  actions -->|"OIDC, no stored secrets"| acr & ca_s & ca_p & swa_s & swa_p
```

| Resource | SKU | Shared? | Why this one |
|---|---|---|---|
| Container Apps environment + apps | Consumption | Environment shared, one app per environment | Pay per use, scale to zero ([ADR 0004](../adr/0004-azure-container-apps-for-the-api.md)) |
| Static Web Apps | Free | One per environment | The Flutter web build is static files ([ADR 0005](../adr/0005-azure-static-web-apps-for-the-web-app.md)) |
| PostgreSQL Flexible Server | Burstable B1ms | Server shared, one database and login per environment | Cheapest managed PostgreSQL ([ADR 0006](../adr/0006-postgresql-flexible-server-shared.md)) |
| IoT Hub | F1 (free) | Shared, devices prefixed by environment | One free hub per subscription ([ADR 0007](../adr/0007-azure-iot-hub-for-the-esp32-nodes.md)) |
| Container Registry | Basic | Shared | Images are promoted, not rebuilt ([ADR 0011](../adr/0011-build-once-promote-by-tree-sha.md)) |
| Key Vault | Standard, RBAC | One per environment + one for the platform | An environment's identity cannot read another's secrets |
| Log Analytics + App Insights | Pay as you go, 0.5 GB/day cap | Shared | Logs of both environments, capped |
| DNS zone | — | Shared, off | Created once a domain is bought |

Staging and production differ only in their Terraform variables: production keeps one API replica
running so the gate answers at once, staging scales to zero. Details:
[environments](environments.md).

## How the pieces talk

| From | To | How | Detail |
|---|---|---|---|
| Browser | Static Web App | HTTPS | [request flow](request-flow.md) |
| Browser, Android app | API | HTTPS + bearer token, CORS allow-list | [request flow](request-flow.md) |
| API | PostgreSQL | TLS, password from Key Vault | [request flow](request-flow.md) |
| ESP32 | IoT Hub | MQTT over TLS, SAS token | [device flow](device-flow.md) |
| IoT Hub | API | Event Grid webhook with a key | [device flow](device-flow.md) |
| API | ESP32 | IoT Hub direct method (HTTP polling as fallback) | [device flow](device-flow.md) |
| GitHub Actions | Azure | OIDC federated credentials per GitHub environment | [security](security.md) |

## Data model

The API keeps the compound's data as one JSON document (a JSONB row in PostgreSQL, see
`backend/demo_server/store.py`); the collections below are its top-level keys. Device traffic has
its own tables (`device_command`, `device_report`, `device_ack`) so frequent node reports never
rewrite the document.

```mermaid
erDiagram
  UNIT ||--o{ USER : "lives in"
  UNIT ||--o{ PASS : "invites"
  UNIT ||--o{ RESERVATION : "books"
  UNIT ||--o{ BOOKING : "books"
  UNIT ||--o{ MEMBERSHIP : "holds"
  UNIT ||--o{ CHARGE : "is billed"
  UNIT ||--o{ PAYMENT : "pays"
  UNIT ||--o{ MAINTENANCE : "requests"
  UNIT ||--o{ DELIVERY : "receives"
  UNIT ||--o{ GATE_EVENT : "appears in"
  USER ||--o{ RESERVATION : "makes"
  USER ||--o{ BOOKING : "makes"
  PARKING_SPOT ||--o{ RESERVATION : "is held by"
  PASS |o--o{ RESERVATION : "guest parking"
  DEVICE ||--o{ DEVICE_COMMAND : "receives"
  DEVICE ||--|| DEVICE_REPORT : "last report"
  DEVICE_COMMAND ||--o| DEVICE_ACK : "acknowledged by"
  DEVICE ||--o{ PARKING_SPOT : "senses (P1)"

  UNIT {
    string id PK "A-101, V-07"
    string type "apartment or villa"
  }
  USER {
    string id PK
    string email
    string role "owner, member, security, admin"
    string unit FK
    bool active
  }
  PASS {
    string id PK
    string type "visitor or ride"
    string unit FK
    int valid_from
    int valid_to
    bool single_use
  }
  PARKING_SPOT {
    string id PK "P1-01"
    string zone "P1 gated, P3 open"
    bool occupied
  }
  RESERVATION {
    string id PK
    string lot
    string spot FK
    string unit FK
    string user_id FK
    int start
    int end
    int entries
  }
  BOOKING {
    string id PK
    string facility "padel-1, padel-2, football"
    string date
    int hour
    string unit FK
  }
  MEMBERSHIP {
    string id PK
    string plan
    string unit FK
    int start
    int end
  }
  CHARGE {
    string id PK
    string unit FK
    string kind
    float amount
  }
  PAYMENT {
    string id PK
    string unit FK
    float amount
    string method
  }
  MAINTENANCE {
    string id PK
    string unit FK
    string category
    string status
  }
  DELIVERY {
    string id PK
    string unit FK
    string status "pending, approved, rejected"
  }
  GATE_EVENT {
    string id PK
    string kind
    string decision "granted or denied"
    string reason
    float ts
  }
  DEVICE {
    string id PK "gate-node-01"
  }
  DEVICE_COMMAND {
    string id PK
    string device FK
    json payload "target, action, hold_s"
  }
  DEVICE_REPORT {
    string device PK
    json report "spots, faults, online"
  }
  DEVICE_ACK {
    string command_id PK
    bool ok
  }
```

The target data model for a full product (normalised tables) is in the
[system design](../system-design.md#7-data-model).
