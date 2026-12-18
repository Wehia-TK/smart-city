# Infrastructure

Terraform for every Azure resource, in [`infra/`](../../infra/) (phase 4 of the
[DevOps plan](../devops-plan.md)).

## Contents

| Document | Status | Covers |
|---|---|---|
| [`terraform.md`](terraform.md) | Written | Layout, modules, state, naming, validation, roles, how to plan and apply, cost |

## Layout (decided)

```text
infra/
  bootstrap/   state storage account (local state, applied once)
  modules/     one reusable module per concern, each with validation, tests and a README
  platform/    shared resources            -> platform.tfstate
  envs/
    staging/   staging resources            -> staging.tfstate
    prod/      production resources         -> prod.tfstate
```

```mermaid
flowchart TB
  bootstrap[bootstrap: state storage] --> platform
  platform[platform root] -->|remote state outputs| staging[envs/staging]
  platform -->|remote state outputs| prod[envs/prod]
  modules[(modules/)] -.-> platform
  modules -.-> staging
  modules -.-> prod
```

Why it is laid out this way: [ADR 0008](../adr/0008-terraform-layout-and-remote-state.md).
How CI reaches Azure without stored secrets: [ADR 0009](../adr/0009-github-oidc-to-azure.md).

## Local tools

Terraform, TFLint and Trivy are needed locally (devops plan, step 0.3):

```powershell
winget install Hashicorp.Terraform TerraformLinters.tflint AquaSecurity.Trivy
az login
```
