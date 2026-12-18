# Incident: something is down

**Status:** written, not yet tested end to end.

## First five minutes

1. **Is the API up?**

   ```powershell
   curl https://<api host>/api/health
   ```

   `database: "error"` → PostgreSQL (step 3). No answer → the Container App (step 2).
2. **Container App:**

   ```powershell
   az containerapp show -g rg-sc-prod-neu -n ca-sc-api-prod --query "{state:properties.runningStatus, revision:properties.latestRevisionName, image:properties.template.containers[0].image}"
   az containerapp logs show -g rg-sc-prod-neu -n ca-sc-api-prod --tail 100
   ```

   A crash loop after a deploy → [roll back](rollback.md). `ConfigError` in the log → a
   missing or weak `SC_SECRET` / `SC_CORS_ORIGINS` (see `backend/demo_server/config.py`).
3. **PostgreSQL:** `az postgres flexible-server show -g rg-sc-platform-neu -n <server> --query state`.
   `Stopped` → [start it](stop-start-postgres.md).
4. **Barrier does not open / spots not live:**
   - `/api/health` shows `device_transport: "iothub"`;
   - `az iot hub device-identity show --hub-name <hub> -d prod-gate-node-01 --query connectionState`;
   - Event Grid delivery failures: Azure portal → the hub's system topic → Metrics → *Dropped /
     Failed deliveries*;
   - if the node is disconnected, commands fall back to HTTP polling only when the firmware polls.
5. **Everything else:** Log Analytics (`log-sc-platform-neu`), query:

   ```kusto
   ContainerAppConsoleLogs_CL
   | where ContainerAppName_s startswith "ca-sc-api"
   | where TimeGenerated > ago(30m)
   | order by TimeGenerated desc
   ```

## Afterwards

Write down what happened, the cause and the fix in the pull request that fixes it, and add a test
or an alert so it cannot happen silently again.
