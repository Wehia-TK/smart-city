# ESP32 parking barrier: design

Status: draft, waiting for approval. Date: 2026-11-22.

## Intent

When a valid QR is scanned at the main gate or the P1/P2 lot gates in the app, the matching real servo barrier lifts. This is the first real hardware link between the app and an ESP32. It replaces the purely virtual barrier. The demo runs on a laptop and a phone.

## Goals

- A granted scan at the main gate (`_decide`) or a lot gate (`_lot_gate`) makes the right barrier (main gate, P1 or P2) lift within about a second, hold, then lower.
- One ESP32 drives all three barriers (three servos). It merges the gate station and the parking station from `docs/hardware-bom.md` into one node.
- The server and firmware are built around a **device** that can host several **modules**, so traffic lights, street lights and air sensors can be added to the same ESP32 later without redoing the link.

## Non-goals

- Spot sensors. Paused on purpose, to be done as the next step.
- The gate's IR beam interlock, guard button, LCD and LEDs (`docs/hardware-bom.md` §1). They are the next modules on this same node. Until the beam exists, the gate barrier closes on its timer only, so it is not safe for a real car.
- Azure IoT Hub. This step talks straight to the Flask server over local WiFi.
- Strong device security. A shared device key is enough for the demo.
- Keeping old commands for history. They expire in seconds. (The gate log already records every scan.)

## Anti-goals

- A stale scan must never lift the barrier late. A command the ESP32 didn't pick up in time is dropped.
- A dead or offline ESP32 must not break or slow down scanning.

## Constraints

- Arduino IDE, ESP32 (WiFi), servo barrier.
- **The app will move to the cloud**, so the same firmware must work against both the laptop server (`start-demo.bat`) and a hosted one. The hosted app is serverless (Vercel today): no long-lived connections, several instances, no shared memory. The ESP32 only ever makes outbound HTTPS calls, so it works from any WiFi without a fixed IP.
- The existing store is one JSON blob (`DB`) in Upstash Redis, reloaded at most every 4 s on reads and rewritten whole on every `commit()`. Commands and heartbeats must **not** go in that blob: a 4 s stale read would delay the barrier, and the poll's own writes could overwrite other writes.
- Servos draw current spikes that reset an ESP32 on USB power. Power them from a separate 5 V supply and join all grounds (see `docs/hardware-bom.md`). With three servos, one of them an MG996R (about 2.5 A stalled), use a 5 V supply of at least 3 A.
- When air sensors are added to the same board later, analog sensors must use ADC1 pins only, because ADC2 doesn't work while WiFi is on.
- Safety-relevant logic stays on the node, not in the cloud.

## Approaches considered

| | How | Trade-offs |
|---|---|---|
| **A. ESP32 polls the server (chosen)** | ESP32 calls `GET /api/device/<id>/poll` about twice a second and gets pending commands | About 0.5 s delay. No fixed IP needed on the ESP32. Simplest firmware. Same shape as IoT Hub direct methods later |
| B. Server pushes to the ESP32 | ESP32 runs a web server, Flask POSTs to it | Instant, but needs the ESP32's IP, breaks on isolated hotspots, and an offline board would stall scans |
| C. WebSocket / long-poll | Persistent connection | Instant, but more code on both sides for one barrier |

Chosen: A, assumed from the conversation. Say so if you want B or C instead.

## Design

### Server (`backend/demo_server/app.py`)

- `DEVICES` config: `{"gate-node-01": {"key": "<shared key from env>", "modules": ["barrier-gate", "barrier-P1", "barrier-P2"]}}`.
- A small **device transport** layer, kept separate from the gate logic: `send_command(device, target, action)`, `take_commands(device)`, `ack(device, id)`, `last_seen(device)`. Gate code only calls `send_command`.
  - With Redis configured (cloud), the queue and heartbeat live in their **own Redis keys** (a list per device plus a `last_seen` key with a short expiry), using single atomic commands.
  - Without Redis (laptop), the same functions use in-memory structures behind the existing `lock`.
  - Later, an Azure IoT Hub implementation (direct methods) can replace polling without touching the gate code.
- A command is `{id, device, target, action, hold_s, ts}`.
- In `gate_scan`, when the decision is `granted`, enqueue `{target: "barrier-" + location, action: "open", hold_s: 5}` for the device that owns that module, where location is `gate` (main gate), `P1` or `P2`. Clubhouse scans and denials never open a barrier. Commands expire after 10 s.
- `GET /api/device/<id>/poll` (header `X-Device-Key`): returns the pending commands for that device and records `last_seen`.
- `POST /api/device/<id>/ack` `{command_id, ok}`: marks the command done.
- The scan response gains `barrier: "queued" | "offline"`, where offline means the device has not polled in the last few seconds. The scanner view can show it. The existing grant/deny logic is unchanged.

### Firmware (`firmware/compound-node/`, Arduino IDE)

- `compound-node.ino`: connects to WiFi (reconnects on drop), runs the poll loop, and sends each command to the module named in `target`.
- `barrier.h`: one servo per barrier, using the ESP32Servo library. Open, hold and close are timed with `millis()`, not `delay()`, so polling and later modules keep running.
- `config.example.h` (committed) and `config.h` (git-ignored): WiFi name and password, server URL (`http://` on the laptop, `https://` in the cloud), device id, device key.
- HTTPS uses `WiFiClientSecure`. The device key must never go over plain HTTP outside the local demo. For the cloud, pin the server's root certificate; skipping verification is allowed only as a clearly labeled demo switch in `config.h`.
- Poll interval is a config value (starts at 1 s). Polling costs requests: at 1 s it is about 86,000 a day per device, which may exceed free cloud and Redis tiers (limits not checked). The builder should measure this on the hosted setup and pick the interval (or move to IoT Hub) before the demo.
- Barriers start closed and stay closed if WiFi or the server is unavailable.

### Testing

- Send a scan to `/api/gate/scan` with a valid reservation QR for P1, then for P2. Check the right servo moves.
- Scan an invalid QR. Nothing moves.
- Unplug the ESP32, scan, and confirm the response says `offline` and the scan still completes.
- Check the serial monitor for the poll, open and ack sequence.

## Left to the builder

GPIO pins, servo angles, hold time, poll interval, and the exact `config.h` fields. Library versions are to be pinned in the sketch README.
