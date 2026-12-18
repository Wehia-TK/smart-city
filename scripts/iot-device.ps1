<#
.SYNOPSIS
  Creates (or shows) a node's identity on the IoT Hub and stores its connection string in the
  environment's Key Vault.

.DESCRIPTION
  Device ids carry the environment on the shared hub: gate-node-01 in staging is
  staging-gate-node-01 (ADR 0007). The connection string goes into the environment's Key Vault as
  device-<node id>, and the values for firmware/compound-node/config.h are printed, together with
  the command that runs the device simulator instead of a board.

  Needs: az (logged in, with the azure-iot extension, installed on first use) and an Azure test
  cycle running (scripts/azure-up.ps1).

.EXAMPLE
  ./scripts/iot-device.ps1 -Environment staging -Device gate-node-01
#>
[CmdletBinding()]
param(
  [ValidateSet('staging', 'prod')]
  [string]$Environment = 'staging',
  [ValidatePattern('^[a-z0-9-]+$')]
  [string]$Device = 'gate-node-01',
  [string]$PlatformResourceGroup = 'rg-sc-platform-neu'
)

$ErrorActionPreference = 'Stop'

function Invoke-Az {
  $output = az @args
  if ($LASTEXITCODE -ne 0) { throw "az $($args -join ' ') failed" }
  return $output
}

Invoke-Az extension add --name azure-iot --upgrade --only-show-errors | Out-Null

$hub = Invoke-Az iot hub list -g $PlatformResourceGroup --query '[0].name' -o tsv
if (-not $hub) { throw "No IoT Hub in $PlatformResourceGroup. Start a test cycle with scripts/azure-up.ps1 first." }
$deviceId = "$Environment-$Device"

az iot hub device-identity show -n $hub -d $deviceId --only-show-errors 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
  Write-Host "Creating $deviceId on $hub"
  Invoke-Az iot hub device-identity create -n $hub -d $deviceId --only-show-errors | Out-Null
} else {
  Write-Host "$deviceId already exists on $hub"
}
$connectionString = Invoke-Az iot hub device-identity connection-string show -n $hub -d $deviceId `
  --query connectionString -o tsv

$vault = Invoke-Az keyvault list -g "rg-sc-$Environment-neu" --query '[0].name' -o tsv
Invoke-Az keyvault secret set --vault-name $vault --name "device-$Device" --value $connectionString `
  --content-type 'IoT Hub device connection string' --output none
Write-Host "Stored in Key Vault $vault as device-$Device"

$parts = @{}
foreach ($pair in $connectionString.Split(';')) {
  $kv = $pair.Split('=', 2)
  $parts[$kv[0]] = $kv[1]
}

Write-Host ''
Write-Host 'firmware/compound-node/config.h (keep it out of git; it is ignored):' -ForegroundColor Cyan
Write-Host '  #define USE_IOT_HUB 1'
Write-Host "  #define IOT_HUB_HOST `"$($parts.HostName)`""
Write-Host "  #define IOT_DEVICE_ID `"$deviceId`""
Write-Host '  #define IOT_DEVICE_KEY "<SharedAccessKey from the device-' -NoNewline
Write-Host "$Device secret>`""
Write-Host ''
Write-Host 'No board? Run the simulator instead:' -ForegroundColor Cyan
Write-Host '  pip install -r backend/tools/requirements.txt'
Write-Host "  `$cs = az keyvault secret show --vault-name $vault --name device-$Device --query value -o tsv"
Write-Host '  python backend/tools/device_simulator.py --connection-string $cs --flip-every 20'
