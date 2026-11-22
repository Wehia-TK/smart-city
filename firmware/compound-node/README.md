# compound-node (ESP32)

One ESP32 that opens the **main gate**, **lot P1** and **lot P2** barriers when a QR is scanned in the app. Design: `docs/superpowers/specs/2026-11-22-esp32-parking-barrier-design.md`.

> **Status: not compiled or run on a board yet.** The server side is tested; this sketch was written without a compiler or ESP32 available. Expect to fix small build errors on the first compile, then write the library versions that worked into the table below.

## Setup (Arduino IDE)

1. Install the ESP32 board package, then pick **ESP32 Dev Module**.
2. Library Manager: install **ESP32Servo** and **ArduinoJson** (version 7 or newer).
3. Copy `config.example.h` to `config.h` and fill in WiFi, `SERVER_URL` and the device key.
4. Upload, open the Serial Monitor at **115200**.

| Library | Version that worked |
|---|---|
| ESP32 board package | (fill in) |
| ESP32Servo | (fill in) |
| ArduinoJson | (fill in) |

## Wiring

| Servo | ESP32 pin |
|---|---|
| Main gate (MG996R) | GPIO 21 |
| Lot P1 | GPIO 18 |
| Lot P2 | GPIO 19 |

- Power the servos from a **separate 5 V supply of at least 3 A** (the MG996R alone can draw about 2.5 A stalled). Do not use the ESP32's USB or 5 V pin.
- Join the supply's ground to the ESP32 ground.
- Analog sensors added later must use ADC1 pins (GPIO 32-39), because ADC2 stops working while WiFi is on.

## What you should see

```
[wifi] connecting to <ssid>
[cmd] barrier-P1 open 5000 ms -> done
[ack] a1b2c3d4 ok=1 -> http 200
```

After a granted scan the matching arm lifts, stays up 5 s, and lowers. Denied scans, wrong-lot scans and clubhouse scans do nothing. Pull the power or WiFi: arms stay down.

## Laptop vs cloud

- Laptop: `SERVER_URL` is `http://<laptop-ip>:5000`. The default device key `demo-device-key` works.
- Hosted: use an `https://` URL, set `SC_DEVICE_KEYS=gate-node-01=<long random key>` on the server, and put the same key in `config.h`. Paste the server's root certificate into `ROOT_CA`. `ALLOW_INSECURE_TLS` skips certificate checks and is a demo-only shortcut.
- **Cost:** one poll per second is about 86,000 requests a day for this node. That may exceed free tiers (limits not checked). Measure on the hosted setup, then raise `POLL_INTERVAL_MS` or move to IoT Hub. Polling also adds up to one interval of delay between the scan and the arm lifting.
- **Hosted app: this can take the whole app down.** The command queue lives in the same Upstash Redis database as the app's data, and each poll is two Redis commands (about 172,000 a day at 1 s). If the free-tier command limit runs out, logins and scans fail too, not just the barrier. For the hosted app, set `POLL_INTERVAL_MS` to 2000 or more, check the current Upstash limit first, and consider a separate Upstash database for devices.
- Networking runs in its own task, so a slow or unreachable server cannot delay lowering an arm: `loop()` only handles barriers and never waits on the network.

## Adding a module

Write a header like `barrier.h` with `handles(target)`, `update()` and a command method, register its target name in `DEVICES` in `backend/demo_server/seed.py`, and call it from `runCommand()` and `loop()`.
