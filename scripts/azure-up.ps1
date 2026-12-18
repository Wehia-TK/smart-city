<#
.SYNOPSIS
  Starts an Azure test cycle: creates the shared platform and points GitHub at it.

.DESCRIPTION
  Azure resources only exist while something is being tested (docs/infra/terraform.md,
  "Test cycle"). This script:
    1. applies infra/bootstrap (state storage) and infra/platform with your public IP allowed
       through the PostgreSQL firewall;
    2. stores the tenant, subscription and each environment's deploy identity as GitHub secrets,
       and sets AZURE_DEPLOY_ENABLED=true so the CD workflows deploy;
    3. creates the staging gate node's IoT Hub identity (scripts/iot-device.ps1);
    4. starts "CD staging" on develop, which pushes the image and applies envs/staging.
  Run scripts/azure-down.ps1 as soon as the test is over.

  Needs: az (logged in), terraform, gh (logged in, admin on the repository).

.EXAMPLE
  ./scripts/azure-up.ps1
#>
[CmdletBinding()]
param(
  [string]$Repository = 'Wehia-TK/smart-city',
  [switch]$SkipStagingDeploy
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

function Invoke-Checked([string]$what, [scriptblock]$command) {
  Write-Host "==> $what" -ForegroundColor Cyan
  & $command
  if ($LASTEXITCODE -ne 0) { throw "$what failed (exit $LASTEXITCODE)" }
}

foreach ($tool in 'az', 'terraform', 'gh') {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool is not installed" }
}
$account = az account show --query '{sub:id, tenant:tenantId, name:name}' -o json | ConvertFrom-Json
if (-not $account) { throw 'Run az login first' }
Write-Host "Subscription: $($account.name)"

$ip = (Invoke-RestMethod -Uri 'https://api.ipify.org').Trim()
$env:TF_VAR_operator_ip_addresses = "[`"$ip`"]"

Push-Location (Join-Path $root 'infra/bootstrap')
try {
  Invoke-Checked 'terraform init (bootstrap)' { terraform init -input=false }
  Invoke-Checked 'terraform apply (bootstrap)' { terraform apply -input=false -auto-approve }
} finally { Pop-Location }

Push-Location (Join-Path $root 'infra/platform')
try {
  Invoke-Checked 'terraform init (platform)' { terraform init -input=false -backend-config=backend.hcl }
  Invoke-Checked 'terraform apply (platform)' { terraform apply -input=false -auto-approve }
  $environments = terraform output -json environments | ConvertFrom-Json
} finally { Pop-Location }

Invoke-Checked 'GitHub: tenant and subscription' {
  gh secret set AZURE_TENANT_ID --repo $Repository --body $account.tenant
  gh secret set AZURE_SUBSCRIPTION_ID --repo $Repository --body $account.sub
}
Invoke-Checked 'GitHub: deploy identities' {
  gh secret set AZURE_CLIENT_ID --repo $Repository --env staging --body $environments.staging.deploy_client_id
  gh secret set AZURE_CLIENT_ID --repo $Repository --env Production --body $environments.prod.deploy_client_id
}
Invoke-Checked 'GitHub: enable deployments' {
  gh variable set AZURE_DEPLOY_ENABLED --repo $Repository --body true
}

Invoke-Checked 'IoT Hub: staging gate node identity' {
  & (Join-Path $PSScriptRoot 'iot-device.ps1') -Environment staging -Device gate-node-01
  $global:LASTEXITCODE = 0
}

if (-not $SkipStagingDeploy) {
  Invoke-Checked 'Start CD staging on develop' { gh workflow run cd-staging.yml --repo $Repository --ref develop }
  Write-Host "Follow it with: gh run watch --repo $Repository"
}

Write-Host ''
Write-Host 'Azure is up and billing. Run ./scripts/azure-down.ps1 when the test is over.' -ForegroundColor Yellow
