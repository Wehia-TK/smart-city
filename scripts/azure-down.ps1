<#
.SYNOPSIS
  Ends an Azure test cycle: stops deployments and destroys everything in reverse order.

.DESCRIPTION
  1. Sets AZURE_DEPLOY_ENABLED=false so no workflow deploys while resources disappear.
  2. Destroys envs/prod, envs/staging and the platform.
  3. With -IncludeState, also destroys the Terraform state storage (bootstrap).
  4. Lists any rg-sc-* resource group that is still there.

  Needs: az (logged in), terraform, gh (logged in, admin on the repository).

.EXAMPLE
  ./scripts/azure-down.ps1
.EXAMPLE
  ./scripts/azure-down.ps1 -IncludeState
#>
[CmdletBinding()]
param(
  [string]$Repository = 'Wehia-TK/smart-city',
  [switch]$IncludeState
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Invoke-Checked([string]$what, [scriptblock]$command) {
  Write-Host "==> $what" -ForegroundColor Cyan
  & $command
  if ($LASTEXITCODE -ne 0) { throw "$what failed (exit $LASTEXITCODE)" }
}

Invoke-Checked 'GitHub: disable deployments' {
  gh variable set AZURE_DEPLOY_ENABLED --repo $Repository --body false
}

# Environment roots drop their databases, so this machine must get through the PostgreSQL firewall.
$ip = (Invoke-RestMethod -Uri 'https://api.ipify.org').Trim()
$env:TF_VAR_operator_ip_addresses = "[`"$ip`"]"
# Destroy does not use the image, but the variable is required and validated.
$placeholderImage = 'placeholder.azurecr.io/smart-compound-api:destroy'

$platformDir = Join-Path $root 'infra/platform'
$registry = terraform "-chdir=$platformDir" output -raw container_registry_name 2>$null
$platformUp = $LASTEXITCODE -eq 0 -and $registry

if ($platformUp) {
  # Keep the firewall rule for this IP while the environments are destroyed.
  Push-Location (Join-Path $root 'infra/platform')
  try { Invoke-Checked 'allow this IP through the database firewall' { terraform apply -input=false -auto-approve } }
  finally { Pop-Location }
}

foreach ($envDir in 'infra/envs/prod', 'infra/envs/staging') {
  Push-Location (Join-Path $root $envDir)
  try {
    Invoke-Checked "terraform init ($envDir)" { terraform init -input=false -backend-config=backend.hcl }
    Invoke-Checked "terraform destroy ($envDir)" {
      terraform destroy -input=false -auto-approve -var "api_image=$placeholderImage"
    }
  } finally { Pop-Location }
}

Push-Location (Join-Path $root 'infra/platform')
try {
  Invoke-Checked 'terraform init (platform)' { terraform init -input=false -backend-config=backend.hcl }
  Invoke-Checked 'terraform destroy (platform)' { terraform destroy -input=false -auto-approve }
} finally { Pop-Location }

if ($IncludeState) {
  Push-Location (Join-Path $root 'infra/bootstrap')
  try { Invoke-Checked 'terraform destroy (bootstrap)' { terraform destroy -input=false -auto-approve } }
  finally { Pop-Location }
}

$left = az group list --query "[?starts_with(name,'rg-sc-')].name" -o tsv
if ($left) {
  Write-Warning "Still in Azure: $($left -join ', ')"
} else {
  Write-Host 'Nothing left in Azure.' -ForegroundColor Green
}
