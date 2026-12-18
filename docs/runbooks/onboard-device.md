# Onboard a device on IoT Hub

How to connect an ESP32 access node, or the device simulator standing in for one, to Azure IoT
Hub during a test cycle ([ADR 0007](../adr/0007-azure-iot-hub-for-the-esp32-nodes.md)).

## How the pieces fit

```mermaid
sequenceDiagram
  participant Node as ESP32 / simulator
  participant Hub as IoT Hub (F1)
  participant EG as Event Grid
  participant API as API (Container App)
  Node->>Hub: MQTT over TLS, SAS token from the device key
  Node->>Hub: report {"spots":"P1-01:1,...","faults":""} on change and every 60 s
  Hub->>EG: DeviceTelemetry / DeviceConnected / DeviceDisconnected
  EG->>API: POST /api/iot/events?key=... (only devices/<environment>-*)
  API->>Hub: direct method "barrier" {"target":"barrier-P1","action":"open","hold_s":5}
  Hub->>Node: $iothub/methods/POST/barrier/?$rid=1
  Node-->>Hub: $iothub/methods/res/200/?$rid=1 {"ok":true}
  Hub-->>API: 200 {"ok":true}
```

If the node is not connected to the hub, the API queues the command for HTTP polling instead,
so firmware without `USE_IOT_HUB` keeps working.

## Steps

1. Start a test cycle: `./scripts/azure-up.ps1`. It already creates `staging-gate-node-01`.
2. For another node or production:

   ```powershell
   ./scripts/iot-device.ps1 -Environment prod -Device gate-node-01
   ```

   The device is `prod-gate-node-01` on the shared hub. Its connection string is stored in the
   environment's Key Vault as `device-gate-node-01`.
3. Connect it:
   - **Board:** put the printed values in `firmware/compound-node/config.h` with
     `USE_IOT_HUB 1`, install the PubSubClient library, upload.
   - **No board:** run the simulator the script prints. With `--flip-every 20` a random P1 spot
     changes every 20 seconds.
4. Check it:
   - the serial monitor (or the simulator) shows `connected` and a first `report`;
   - the parking screen shows P1's spots as live;
   - opening the gate from the security console prints a `barrier` method on the node, and the
     scan result says `queued`.
5. End the test cycle: `./scripts/azure-down.ps1`. The hub and every device identity go with it.

## Limits

- The Free tier allows 8,000 messages a day, commands included. A node sends one report a
  minute (1,440 a day) plus one per change.
- Staging and production share the hub; the Event Grid subscription of each environment only
  takes device ids starting with its own prefix, and the API ignores any other.
