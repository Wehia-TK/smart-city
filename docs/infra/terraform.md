# Terraform

Every Azure resource for Smart Compound is created by the Terraform in [`infra/`](../../infra/).
Why it is laid out this way: [ADR 0008](../adr/0008-terraform-layout-and-remote-state.md).
How the pipeline signs in without secrets: [ADR 0009](../adr/0009-github-oidc-to-azure.md).

## Layout

```text
infra/
  .tflint.hcl            TFLint config (terraform + azurerm rulesets)
  bootstrap/             state storage account; local state, applied once
  platform/              shared resources + each environment's foundation   -> platform.tfstate
  envs/
    staging/             staging application stack                         -> staging.tfstate
    prod/                production application stack                      -> prod.tfstate
  modules/
    naming/                  names and tags for everything
    log_analytics/           workspace (daily cap) + Application Insights
    container_registry/      ACR Basic, admin user off
    container_apps_env/      consumption Container Apps environment
    postgres_server/         Flexible Server B1ms, TLS required, admin password into Key Vault
    key_vault/               RBAC vault, purge protection, role assignments with propagation wait
    iot_hub/                 IoT Hub F1 + service access policy
    budget/                  monthly subscription budget, emails Owners
    dns_zone/                public DNS zone (off until a domain is chosen)
    github_oidc/             Entra app + federated credential for one GitHub environment + its roles
    environment_foundation/  per environment: resource group, Key Vault, API identity, deploy identity
    app_environment/         per environment: database + login, secrets, Static Web App, Container App
```

The two environment roots contain **identical code**; only `backend.hcl` and `terraform.tfvars`
differ.

```mermaid
flowchart TB
  subgraph bootstrap["bootstrap (local state)"]
    st[(Storage account<br/>stsctfstate…<br/>container tfstate)]
  end

  subgraph platform["platform → platform.tfstate"]
    direction TB
    shared["log_analytics · container_registry · container_apps_env<br/>key_vault · postgres_server · iot_hub · budget · dns_zone"]
    fstg["environment_foundation[staging]"]
    fprd["environment_foundation[prod]"]
  end

  subgraph envs["envs/* → staging.tfstate / prod.tfstate"]
    stg["app_environment (staging)"]
    prd["app_environment (prod)"]
  end

  st -. state .- platform
  st -. state .- envs
  platform -->|terraform_remote_state outputs| stg
  platform -->|terraform_remote_state outputs| prd
```

## Who applies what

| Root | Applied by | Why |
|---|---|---|
| `bootstrap` | operator, once | Creates the state storage everything else needs |
| `platform` | operator (`az login`) | Grants roles and creates Entra applications; the pipeline identities deliberately cannot |
| `envs/staging`, `envs/prod` | the deploy pipeline (phase 6), or an operator | Only creates resources inside its own resource group and the shared environment |

### What each environment's deploy identity may do

| Role | Scope | For |
|---|---|---|
| Contributor | its own resource group | Container App, Static Web App, Key Vault secrets |
| AcrPush | container registry | pushing images |
| Contributor | Container Apps environment | placing its app in the shared environment |
| Contributor | PostgreSQL server | opening the firewall for the runner's IP during a deploy |
| Reader | platform resource group | reading shared resources |
| Key Vault Secrets User | platform Key Vault | the PostgreSQL administrator password |
| Storage Blob Data Contributor | state container | its state file |
| EventGrid EventSubscription Contributor | the IoT Hub's Event Grid system topic | subscribing its API to its devices' events |
| Key Vault Secrets Officer | its own Key Vault | writing its secrets |

The `github_oidc` module refuses Owner, User Access Administrator and RBAC Administrator, so no
pipeline identity can grant access to anyone.

## Best practices applied

- **Pinned versions:** `required_version` and providers with `~>` in every root and module;
  `.terraform.lock.hcl` committed for each root with hashes for Linux, Windows and macOS.
- **Validation blocks** on inputs: names against Azure's naming rules, allowed regions and SKUs
  (only Burstable PostgreSQL, IoT Hub F1/S1), object IDs, IP addresses, image references (only the
  project's registry), budget dates, replica counts.
- **No secrets in code or variables:** passwords come from `random_password` and go straight
  into Key Vault; the Container App reads them through Key Vault references with its managed
  identity. Operator IP addresses are passed at run time, never committed. The subscription ID
  comes from the Azure CLI login or `ARM_SUBSCRIPTION_ID`.
- **State:** Azure Storage with versioning, 30-day soft delete, Entra ID access only (account keys
  disabled), one state file per root, locking through blob leases. A delete lock is available
  (`enable_delete_lock`) for when the platform is kept running.
- **Built to be torn down:** resources exist only during a test (see [Test cycle](#test-cycle)),
  so nothing blocks `terraform destroy`: no `prevent_destroy`, Key Vault purge protection off and
  vaults purged on destroy, Log Analytics deleted permanently, so the next apply reuses the names.
- **Consistent names and tags** from the `naming` module (`project`, `environment`,
  `managed-by = terraform`, `repository`).
- **Tests:** `terraform test` with mock providers for `naming`, `key_vault`, `postgres_server`,
  `github_oidc`, `budget` and `app_environment` (19 runs), covering both expected values and
  rejected inputs.
- **Static checks:** `terraform fmt`, `terraform validate`, TFLint (azurerm ruleset) and Trivy
  config scanning, all clean. Accepted Trivy findings are listed with reasons and expiry dates in
  [`.trivyignore`](../../.trivyignore).

## Commands

Prerequisites: Terraform ≥ 1.9, TFLint, Trivy, Azure CLI, `az login`.

```powershell
# checks (from infra/)
terraform fmt -recursive -check
tflint --init; tflint --recursive
trivy config --ignorefile ../.trivyignore .
cd modules/app_environment; terraform init -backend=false; terraform test
```

### First-time setup, in order

```powershell
# 1. state storage (local state, once)
cd infra/bootstrap
terraform init
terraform apply

# 2. shared platform + environment foundations (operator)
cd ../platform
terraform init -backend-config=backend.hcl
$env:TF_VAR_operator_ip_addresses = '["<your public IPv4>"]'
terraform apply

# 3. first API image into the registry (later images come from the pipeline)
$acr = terraform output -raw container_registry_name
az acr login --name $acr
$tree = git rev-parse 'HEAD^{tree}'
docker build -f ../../backend/Dockerfile --build-arg SC_VERSION=$tree -t "$acr.azurecr.io/smart-compound-api:$tree" ../..
docker push "$acr.azurecr.io/smart-compound-api:$tree"

# 4. environments
cd ../envs/staging
terraform init -backend-config=backend.hcl
terraform apply -var "api_image=$acr.azurecr.io/smart-compound-api:$tree"
cd ../prod
terraform init -backend-config=backend.hcl
terraform apply -var "api_image=$acr.azurecr.io/smart-compound-api:$tree"
```

After step 2, put each environment's `deploy_client_id` (from `terraform output environments`)
into the matching GitHub environment as `AZURE_CLIENT_ID`, together with `AZURE_TENANT_ID` and
`AZURE_SUBSCRIPTION_ID` (phase 6).

## Test cycle

Azure resources are **not** kept running. Apply when something has to be tested on Azure, then
destroy straight away. `scripts/azure-up.ps1` and `scripts/azure-down.ps1` do the whole cycle,
including the GitHub secrets and the `AZURE_DEPLOY_ENABLED` variable the CD workflows check.
By hand, destroy in the reverse order of creation:

```powershell
# up: steps 1-4 of "First-time setup" above
# ... test ...

# down
cd infra/envs/prod;    terraform destroy -var "api_image=$acr.azurecr.io/smart-compound-api:$tree"
cd ../staging;         terraform destroy -var "api_image=$acr.azurecr.io/smart-compound-api:$tree"
cd ../../platform;     terraform destroy
cd ../bootstrap;       terraform destroy   # optional: the state account costs cents a month
```

The environment roots need your IP in the PostgreSQL firewall to drop their databases, so keep
`TF_VAR_operator_ip_addresses` set. Afterwards, check that nothing is left:

```powershell
az group list --query "[?starts_with(name,'rg-sc-')].name" -o tsv
```

A Container App or PostgreSQL server that exists for a two-hour test costs a few cents; the
budget alert still covers forgotten resources.

## Expected monthly cost

The figures below are for keeping everything running for a whole month, which the test cycle
avoids.

| Resource | Approximate cost |
|---|---|
| PostgreSQL Flexible Server B1ms + 32 GB | ~$16–20 (storage only, ~$4, while stopped) |
| Container Apps: production at 1 replica, staging scaled to zero | ~$0–15 |
| Container Registry Basic | ~$5 |
| Log Analytics (0.5 GB/day cap), Key Vault, IoT Hub F1, Static Web Apps Free, budget | ~$0–3 |
| State storage account | < $0.10 |
| **Total** | **~$25–45** |

The budget emails subscription Owners at 50 %, 80 % and 100 % of $50 spent, and when the month is
forecast to exceed it.
