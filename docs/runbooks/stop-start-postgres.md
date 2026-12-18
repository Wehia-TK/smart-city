# Stop and start PostgreSQL

**Status:** written, not yet tested end to end.

## When

A test cycle spans several days and nobody uses the system overnight. A stopped server bills only
its storage (about $4 a month instead of $16–20).

## Steps

```powershell
$server = az postgres flexible-server list -g rg-sc-platform-neu --query "[0].name" -o tsv
az postgres flexible-server stop  -g rg-sc-platform-neu -n $server
az postgres flexible-server start -g rg-sc-platform-neu -n $server
```

While it is stopped the API answers `/api/health` with `"database": "error"` and every data request
fails; stop production's API too if anyone might use it:
`az containerapp update -g rg-sc-prod-neu -n ca-sc-api-prod --min-replicas 0 --max-replicas 0`
(put back with `--min-replicas 1 --max-replicas 2`).

## Know

- Azure starts a stopped server again by itself after 7 days.
- Terraform does not track the stopped state, so `terraform apply` neither starts nor stops it.
- Destroying everything at the end of the cycle (`azure-down.ps1`) is cheaper still.

## Check

`az postgres flexible-server show -g rg-sc-platform-neu -n $server --query state` says `Stopped` or
`Ready`.
