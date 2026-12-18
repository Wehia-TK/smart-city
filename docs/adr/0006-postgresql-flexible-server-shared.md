# 0006. PostgreSQL Flexible Server, one shared server with a database per environment

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

All application data is currently one JSON document stored in Upstash Redis (or a local file),
read and rewritten whole on every change. The system design calls for PostgreSQL. We need a
managed PostgreSQL on Azure for staging and production on a student budget.

## Decision drivers

- Managed service: backups, patching, high availability options handled by Azure
- Lowest fixed monthly cost
- Staging and production data must never mix

## Options considered

1. **One Flexible Server (Burstable B1ms), two databases** (`sc_staging`, `sc_prod`)
2. **Two Flexible Servers**, one per environment
3. **Azure Cosmos DB for PostgreSQL** or another serverless database

## Decision

We use **Azure Database for PostgreSQL Flexible Server**, **one Burstable B1ms server** with
**one database and one login per environment**. Each environment's API connects only to its own
database with its own credentials, which are stored in Key Vault.

The first step keeps the current data model: the JSON document moves into a `JSONB` row with row
locking (no lost updates between replicas). A relational schema based on the ERD can follow as a
separate change.

## Consequences

**Good**

- About half the cost of two servers; the server can be stopped between demos (storage is still
  billed)
- Separate databases and logins keep environments' data apart

**Bad, and what we do about it**

- Staging load can affect production performance; acceptable at demo scale
- A server-level change (version upgrade, restart) hits both environments; such changes are
  planned and done outside demo times
- A stopped server restarts itself after 7 days; documented in the stop/start runbook

## Pros and cons of the options

### Two servers

- Good: full isolation
- Bad: roughly doubles the largest fixed cost in the platform

### Serverless alternatives

- Good: scale to zero
- Bad: different engine or limits; not what the system design specifies

## Links

- [0010. One shared platform for staging and production](0010-shared-platform-for-staging-and-production.md)
- [System design, data model](../system-design.md)
