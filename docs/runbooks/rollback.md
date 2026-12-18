# Roll back

**Status:** written, not yet tested end to end.

## When

A release is broken in staging or production and the deploy pipeline did not roll back by itself
(its smoke test passed but something else is wrong).

## Steps

1. Find the image that worked:

   ```powershell
   $rg = 'rg-sc-prod-neu'; $app = 'ca-sc-api-prod'   # or rg-sc-staging-neu / ca-sc-api-staging
   az containerapp revision list -g $rg -n $app --query "[].{name:name, created:properties.createdTime, image:properties.template.containers[0].image, active:properties.active}" -o table
   ```

2. Put it back (the app runs in single-revision mode, so this replaces the broken revision):

   ```powershell
   az containerapp update -g $rg -n $app --image "<registry>/smart-compound-api@sha256:<good digest>"
   ```

3. If the web app is broken too, re-run the last good deploy instead, which rebuilds the web app
   for that commit: `gh workflow run cd-production.yml --ref <good tag> -f tag=<good tag>`.

## Check

`curl https://<api host>/api/health` reports the good tree SHA, and the problem is gone.

## Afterwards

Fix forward with a `hotfix/x.y.z` branch ([release process](../ci-cd/release-process.md)). Rolling
back the API does not roll back data: if the broken version wrote bad data, restore PostgreSQL to a
point in time (`az postgres flexible-server restore`, up to 7 days back) into a new server and
compare before switching.
