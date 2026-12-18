# 0010. One shared platform for staging and production

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

We want a staging environment to test every change before production, but two complete copies of
the infrastructure would roughly double the fixed monthly cost, and Azure allows only one Free
IoT Hub per subscription.

## Decision drivers

- Pay-as-you-go budget (target: about $30–45 a month in total)
- Staging must exercise the same code path and the same kind of services as production
- Staging data and devices must not reach production

## Options considered

1. **Shared platform, separate applications**: shared Postgres server, IoT Hub, registry, Container
   Apps environment, Key Vault, DNS zone and Log Analytics; per-environment Container App,
   database, Static Web App, identity, secrets and hostnames
2. **Two fully separate stacks**
3. **Production only**, no staging

## Decision

We use **one shared platform** (`rg-sc-platform`) with **separate applications per environment**
(`rg-sc-staging`, `rg-sc-prod`).

| Shared | Per environment |
|---|---|
| PostgreSQL server (B1ms) | Database and login |
| IoT Hub (F1), Event Grid topic | Device identities (`<env>-*`), Event Grid subscription |
| Container registry | Image tags are promoted, not rebuilt |
| Container Apps environment | Container App and its managed identity |
| Key Vault (PostgreSQL administrator password) | Own Key Vault for the environment's secrets |
| DNS zone | Records for the environment's hostnames |
| Log Analytics, Application Insights | Resources tagged with the environment |
| Budget alert | |

Each environment's **foundation** (resource group, Key Vault, the API's managed identity and the
GitHub deploy identity, with all their role assignments) is created by the platform root, which an
operator applies. The environment roots, which the pipeline applies, therefore never need the
right to grant access.

*Updated 2026-12-18 while writing the Terraform:* one Key Vault per environment instead of one
shared vault with prefixed secret names. Vaults cost nothing at this scale, and a separate vault
means the staging app's identity cannot read production secrets at all, rather than relying on
naming discipline.

## Consequences

**Good**

- Staging adds only a few dollars a month (it scales to zero)
- Same services and configuration shape in both environments

**Bad, and what we do about it**

- Shared resources are a single point of failure for both environments; acceptable for a
  graduation project and documented as a known risk
- Changes to the platform affect both environments at once; platform changes go through the same
  pull request, plan and review process and are applied outside demo times

## Links

- [0006. PostgreSQL Flexible Server](0006-postgresql-flexible-server-shared.md)
- [0007. Azure IoT Hub (Free)](0007-azure-iot-hub-for-the-esp32-nodes.md)
- [0008. Terraform layout](0008-terraform-layout-and-remote-state.md)
