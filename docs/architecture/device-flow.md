# Device flow

The ESP32 access node runs the main gate barrier, the P1 lot barrier and P1's four spot sensors
with their LEDs. It reaches the API in one of two ways
([ADR 0007](../adr/0007-azure-iot-hub-for-the-esp32-nodes.md)):

- **IoT Hub** (`USE_IOT_HUB 1`): MQTT over TLS to the shared hub; used on Azure.
- **HTTP polling** (default): the node calls `GET /api/device/<id>/poll` every second; used with the
  laptop demo and Vercel, and as the fallback.

The API supports both at once: a command goes to IoT Hub first and falls back to the polling queue.

## Reports and presence (IoT Hub)

```mermaid
sequenceDiagram
  autonumber
  participant Node as ESP32 (or device_simulator.py)
  participant Hub as IoT Hub F1
  participant EG as Event Grid system topic
  participant API as API /api/iot/events
  participant PG as PostgreSQL (device_report)

  Node->>Hub: CONNECT (username host/device/?api-version, password SAS token)
  Hub->>EG: Microsoft.Devices.DeviceConnected
  EG->>API: POST ?key=… (only subjects devices/<environment>-*)
  API->>PG: online = true
  loop on change, and every 60 s
    Node->>Hub: devices/<id>/messages/events {"spots":"P1-01:1,…","faults":""}
    Hub->>EG: Microsoft.Devices.DeviceTelemetry
    EG->>API: POST ?key=…
    API->>API: keep only P1 spots and barrier targets this node owns
    API->>PG: report + online = true
  end
  Node--xHub: connection lost
  Hub->>EG: Microsoft.Devices.DeviceDisconnected
  EG->>API: POST ?key=…
  API->>PG: online = false (last spot states kept)
```

## A command

```mermaid
flowchart TD
  start(["Gate scan granted, or guard opens the gate"]) --> dm["API calls direct method 'barrier'<br/>on ENV-gate-node-01"]
  dm --> res{IoT Hub answer}
  res -->|200 from the node| ack[Ack recorded at once<br/>barrier: queued]
  res -->|4xx/5xx from the node| fail[Ack recorded as failed]
  res -->|404: not connected,<br/>or hub unreachable| queue[Command queued in device_command<br/>expires after 10 s]
  queue --> poll{Node polls over HTTP<br/>within 10 s?}
  poll -->|yes| run[Node runs it, POSTs /ack]
  poll -->|no| drop[Dropped: never opens late]
```

## How the API decides a node is online

```mermaid
stateDiagram-v2
  [*] --> Unknown
  Unknown --> PollingOnline: HTTP poll
  PollingOnline --> Offline: no poll for 5 s
  Unknown --> HubOnline: DeviceConnected or telemetry
  HubOnline --> HubOnline: telemetry (at least every 60 s)
  HubOnline --> Offline: DeviceDisconnected
  HubOnline --> Offline: nothing for 150 s
  Offline --> PollingOnline: HTTP poll
  Offline --> HubOnline: DeviceConnected or telemetry
```

While a node is offline the parking screen falls back to reservations for P1 ("offline") and the
gate still grants scans; the barrier command is simply not delivered.

## Message budget

The Free tier allows 8,000 messages a day, commands included. One node sends a heartbeat a minute
(1,440 a day) plus one message per spot change or fault, and each barrier command is one more.
A busy demo day stays far below the limit.
