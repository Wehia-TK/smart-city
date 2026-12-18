# Architecture

How Smart Compound runs on Azure. The diagrams are Mermaid, drawn alongside phases 4–7 of the
[DevOps plan](../devops-plan.md) and finished in phase 8.

## Contents

| Document | Status | Covers |
|---|---|---|
| `overview.md` | Planned (phase 8) | Azure architecture diagram: shared platform and both environments; data model |
| `environments.md` | Planned (phase 0.4 / 4) | Staging vs production, hostnames, region, domain |
| `request-flow.md` | Planned (phase 8) | Browser and app → Static Web App → API → PostgreSQL |
| `device-flow.md` | Planned (phase 7) | ESP32 → IoT Hub → Event Grid → API; direct methods back to the node |
| `security.md` | Planned (phase 8) | Identities, secrets, Key Vault, scanning, threat notes |
| `cost.md` | Planned (phase 9) | Monthly cost per resource, how to stop Postgres between demos |

## Target architecture at a glance

```mermaid
flowchart LR
  subgraph Users
    web[Browser]
    app[Android app]
    node[ESP32 nodes]
  end

  subgraph Platform["Shared platform (rg-sc-platform)"]
    acr[(Container Registry)]
    cae[Container Apps environment]
    pg[(PostgreSQL Flexible Server)]
    iot[IoT Hub F1]
    eg[Event Grid]
    kv[Key Vault]
    dns[DNS zone]
    log[Log Analytics + App Insights]
  end

  subgraph Env["Per environment (staging / prod)"]
    swa[Static Web App]
    api[Container App: Flask API]
    db[(Database sc_env)]
  end

  web --> swa
  web --> api
  app --> api
  node <-->|MQTT / TLS| iot
  iot --> eg -->|webhook| api
  api -->|direct methods| iot
  api --> db
  db --- pg
  api -. secrets .-> kv
  api -. image .-> acr
  api --- cae
  api -. logs .-> log
  dns -. records .-> swa
  dns -. records .-> api
```

Decisions behind this picture are in the [ADRs](../adr/README.md), especially
[0004](../adr/0004-azure-container-apps-for-the-api.md) to
[0010](../adr/0010-shared-platform-for-staging-and-production.md).
