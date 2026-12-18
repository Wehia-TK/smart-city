# Deploy

**Status:** written, not yet tested end to end.

## When

- Staging: every push to `develop` or `release/*` deploys by itself while a test cycle runs.
- Production: merging a release or hotfix into `main` deploys by itself.
- By hand: to re-deploy after a failed run, or to deploy a tag again.

## Needs

- A test cycle running: `./scripts/azure-up.ps1` (sets `AZURE_DEPLOY_ENABLED=true` and the GitHub
  secrets). Without it, CD staging only builds and scans.
- `gh` logged in with write access.

## Steps

1. **Staging, by hand:**

   ```powershell
   gh workflow run cd-staging.yml --ref develop
   gh run watch
   ```

2. **Production, by hand** (the image for that tag's tree must exist, i.e. staging ran it):

   ```powershell
   gh workflow run cd-production.yml --ref v1.1.0 -f tag=v1.1.0
   gh run watch
   ```

3. **Without GitHub** (an operator, same Terraform the pipeline runs):

   ```powershell
   $env:TF_VAR_operator_ip_addresses = '["<your public IPv4>"]'
   cd infra/envs/staging
   terraform init -backend-config=backend.hcl
   terraform apply -var "api_image=<registry>/smart-compound-api@sha256:<digest>"
   az containerapp update -g rg-sc-staging-neu -n ca-sc-api-staging --image "<registry>/smart-compound-api@sha256:<digest>"
   ```

## Check

- The run summary says `API is healthy on <tree SHA>` and `Web app is up`.
- `curl https://<api host>/api/health` returns `"version": "<tree SHA>"` and `"device_transport": "iothub"`.
- The GitHub environment page (`staging` / `Production`) shows the new deployment with its URL.

## If it fails

The pipeline rolls the API back to the previous image when the smoke test fails. Read the run's
summary, then [rollback](rollback.md) or [incident](incident.md).
