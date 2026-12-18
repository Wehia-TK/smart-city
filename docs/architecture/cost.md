# Cost

Pay-as-you-go subscription with no spending limit, so cost is controlled by design:

1. **Resources exist only during test cycles** (`scripts/azure-up.ps1` … `scripts/azure-down.ps1`).
2. Free tiers wherever they exist: IoT Hub F1, Static Web Apps Free, Container Apps' monthly free
   grant.
3. A **$50 monthly budget** emails subscription Owners at 50 %, 80 % and 100 % spent and when the
   month is forecast to go over.
4. Log Analytics ingestion is capped at 0.5 GB a day.

## Estimates

North Europe list prices, December 2026, rounded. Real numbers from Azure Cost Management replace
these after the first week of test cycles (plan step 9.3).

| Resource | SKU | If left running a month | One 3-hour test cycle |
|---|---|---|---|
| PostgreSQL Flexible Server | B1ms + 32 GB | ~$16–20 | ~$0.08 |
| Container Apps, production | 0.25 vCPU / 0.5 GiB, 1 replica always on | ~$5–10 (after the free grant) | ~$0.02 |
| Container Apps, staging | scales to zero | ~$0–2 | < $0.01 |
| Container Registry | Basic | ~$5 | ~$0.02 |
| Log Analytics + App Insights | ≤ 0.5 GB/day | ~$0–3 | < $0.01 |
| Key Vault ×3 | Standard | < $0.10 | < $0.01 |
| IoT Hub | F1 | $0 | $0 |
| Static Web Apps ×2 | Free | $0 | $0 |
| Event Grid | first 100,000 operations free | $0 | $0 |
| Terraform state storage | LRS, a few MB | < $0.10 | — (kept between cycles) |
| **Total** | | **~$25–40** | **~$0.15** |

The cost of a test cycle is dominated by how long PostgreSQL runs; destroying everything afterwards
brings it back to zero (only the state account, a few cents a month, can stay).

## Saving more

- **Stop PostgreSQL** when a test spans several days but nobody is using it:
  [runbook](../runbooks/stop-start-postgres.md). A stopped server only bills storage and starts
  again by itself after 7 days.
- Keep staging at zero replicas (the default) and production at one only during demos.
- Destroy the bootstrap state account too (`azure-down.ps1 -IncludeState`) for a long break.

## Real numbers

| Period | Cycles | Actual cost | Notes |
|---|---|---|---|
| — | — | — | Filled in from Cost Management after the first week of test cycles |
