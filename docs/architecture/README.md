# Architecture

How Smart Compound runs on Azure. The diagrams are Mermaid (rendered by GitHub), finished in
phase 8 of the [DevOps plan](../devops-plan.md).

## Contents

| Document | Status | Covers |
|---|---|---|
| [`overview.md`](overview.md) | Written | Every Azure resource, how they connect, the data model |
| [`environments.md`](environments.md) | Written | Development vs staging vs production, region, domain |
| [`request-flow.md`](request-flow.md) | Written | Browser and app → Static Web App → API → PostgreSQL; a gate scan end to end |
| [`device-flow.md`](device-flow.md) | Written | ESP32 → IoT Hub → Event Grid → API; direct methods back; online/offline rules |
| [`security.md`](security.md) | Written | Identities, secrets, Key Vault, where scanning runs, threat notes |
| [`cost.md`](cost.md) | Estimates; real numbers after the first test cycles | Cost per resource, per test cycle, how to save more |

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
