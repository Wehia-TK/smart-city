# 0004. Azure Container Apps for the API

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

The Flask API ran as a Vercel serverless function, with state in a single JSON document in
Upstash Redis. Function cold starts forced the ESP32 nodes to use a 10-second HTTP timeout, and
the project's target design is Azure-native. We need somewhere to run a containerised Flask API on
Azure with pay-as-you-go pricing and no servers to manage.

## Decision drivers

- Pay-as-you-go; ideally scale to zero for staging
- No VM patching or cluster management
- Revisions and traffic switching for safe rollbacks
- Custom domains with free managed TLS certificates
- Managed identity for Key Vault and the container registry

## Options considered

1. **Azure Container Apps** (consumption plan)
2. **Azure App Service** (Linux, B1)
3. **Azure Functions** (Python)
4. **Azure Kubernetes Service**

## Decision

We run the API as a container on **Azure Container Apps**, consumption plan, in one shared
Container Apps environment. Staging scales to zero; production keeps one replica so the gate
responds immediately during demos.

## Consequences

**Good**

- Billed per second of use, with a monthly free grant; staging costs close to nothing
- Each deploy creates a revision; rollback is switching traffic back to the previous revision
- Same container image runs locally, in CI, in staging and in production

**Bad, and what we do about it**

- A scaled-to-zero app has a cold start of a few seconds; acceptable for staging, avoided in
  production with one minimum replica
- Container Apps managed certificates need DNS validation records; Terraform creates them

## Pros and cons of the options

### App Service B1

- Good: mature, simple
- Bad: fixed monthly price per plan even when idle; no scale to zero

### Azure Functions

- Good: true serverless
- Bad: would need the Flask app restructured into functions; same cold-start problem as Vercel

### AKS

- Good: full control
- Bad: cluster cost and operational work far beyond the project's needs

## Links

- [0010. One shared platform for staging and production](0010-shared-platform-for-staging-and-production.md)
- [0011. Build once and promote by git tree SHA](0011-build-once-promote-by-tree-sha.md)
