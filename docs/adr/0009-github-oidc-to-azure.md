# 0009. GitHub OIDC to Azure instead of stored credentials

- **Status:** Accepted
- **Date:** 2026-12-18
- **Deciders:** project team

## Context and problem

GitHub Actions must run Terraform and deploy to Azure. The usual shortcut is a service principal
client secret stored as a GitHub secret. Such a secret is long-lived, can leak through logs or a
compromised workflow, and must be rotated by hand. The repository is public, which raises the
stakes.

## Decision drivers

- No long-lived cloud credentials anywhere in GitHub
- Staging workflows must not be able to change production
- Least privilege per environment

## Options considered

1. **OIDC workload identity federation**: GitHub issues a short-lived token per job, Azure trusts
   it for a specific repository and environment
2. **Service principal with a client secret** stored as a GitHub secret
3. **Self-hosted runner** with a managed identity

## Decision

We use **OIDC workload identity federation**. Terraform creates one Entra ID application per
environment with a federated credential bound to
`repo:Wehia-TK/smart-city:environment:staging` or `...:environment:production`. Each identity has
only the roles its environment needs (its own resource group, pushing to the registry, reading the
platform state). Workflows request `id-token: write` only in deploy jobs.

## Consequences

**Good**

- Nothing to leak or rotate; tokens live for minutes
- A staging job cannot obtain production credentials, because the token's subject names the
  environment, and the production environment only runs from release tags

**Bad, and what we do about it**

- Initial setup is more involved than pasting a secret; it is codified in the `github_oidc`
  Terraform module
- The very first platform apply runs from a laptop with `az login`; documented in the infra README

## Pros and cons of the options

### Client secret

- Good: quick to set up
- Bad: long-lived, leak-prone, manual rotation

### Self-hosted runner

- Good: managed identity, no secrets
- Bad: a VM to pay for and patch; unsafe with a public repository

## Links

- [0008. Terraform layout and remote state](0008-terraform-layout-and-remote-state.md)
- [SECURITY.md](../../SECURITY.md)
