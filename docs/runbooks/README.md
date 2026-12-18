# Runbooks

Step-by-step procedures for operating Smart Compound on Azure. Each runbook says when to use it,
what you need, the exact steps, and how to check it worked. A runbook is marked **Tested** once
someone has followed it end to end.

| Runbook | Status | When to use it |
|---|---|---|
| `deploy.md` | Planned (phase 6) | Deploying to staging or production, by pipeline or by hand |
| `rollback.md` | Planned (phase 6) | A release is broken: switch back to the previous revision |
| `rotate-secrets.md` | Planned (phase 9) | Rotating the signing secret, database passwords or device keys |
| `stop-start-postgres.md` | Planned (phase 9) | Saving cost between demos |
| [`onboard-device.md`](onboard-device.md) | Written, not yet tested end to end | Connecting an ESP32 node or the device simulator to IoT Hub |
| `incident.md` | Planned (phase 9) | Something is down: where to look first |

Until the Azure deployment exists, the local demo is covered by the
[demo guide](../demo-guide.md).
