# Runbooks

Step-by-step procedures for operating Smart Compound on Azure. Each runbook says when to use it,
what you need, the exact steps, and how to check it worked. A runbook is marked **Tested** once
someone has followed it end to end.

| Runbook | Status | When to use it |
|---|---|---|
| [`deploy.md`](deploy.md) | Written, not yet tested | Deploying to staging or production, by pipeline or by hand |
| [`rollback.md`](rollback.md) | Written, not yet tested | A release is broken: switch back to the previous image |
| [`rotate-secrets.md`](rotate-secrets.md) | Written, not yet tested | Rotating the signing secret, database passwords, the IoT Hub or device keys |
| [`stop-start-postgres.md`](stop-start-postgres.md) | Written, not yet tested | Saving cost during a multi-day test cycle |
| [`onboard-device.md`](onboard-device.md) | Written, not yet tested | Connecting an ESP32 node or the device simulator to IoT Hub |
| [`incident.md`](incident.md) | Written, not yet tested | Something is down: where to look first |

Azure exists only during test cycles ([Terraform: test cycle](../infra/terraform.md#test-cycle));
the local demo is covered by the [demo guide](../demo-guide.md).
