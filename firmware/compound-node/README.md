# compound-node (ESP32)

One ESP32 that opens the **main gate**, **lot P1** and **lot P2** barriers when a QR is scanned in the app. Design: `docs/superpowers/specs/2026-11-22-esp32-parking-barrier-design.md`.

> **Status: working end to end (2026-11-23).** On core 3.3.13, joined to a phone hotspot at -75 dBm, a granted P1 scan on the hosted app reached the board over HTTPS (pinned root certificate) within one poll: `[cmd] barrier-P1 open 5000 ms -> done`, ack HTTP 200. Only the P1 servo has been wired so far.

## Setup (Arduino IDE)

1. Install the ESP32 board package, then pick **ESP32 Dev Module**.
2. Library Manager: install **ESP32Servo** and **ArduinoJson** (version 7 or newer).
3. Copy `config.example.h` to `config.h` and fill in WiFi, `SERVER_URL` and the device key.
4. Upload, open the Serial Monitor at **115200**.

| Library | Version that worked |
|---|---|
| ESP32 board package (esp32:esp32) | 3.3.13 (4.0.0 found no WiFi networks at all on our ESP32-D0WD board, so stay on 3.3.x) |
| ESP32Servo | 3.2.1 |
| ArduinoJson | 7.4.3 |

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

## Troubleshooting WiFi

The serial log lists every network the board can see at boot, then logs each disconnect with a reason code.

- **`0 networks visible`**: try ESP32 core 3.3.x. Core 4.0.0 saw nothing on our board while 3.3.13 did.
- **Your network listed at -85 dBm or weaker**: too far. The board connects sometimes, then drops. Move it closer, or run a 2.4 GHz hotspot next to it (a phone with "Maximize Compatibility" on, or Windows Mobile hotspot on the 2.4 GHz band).
- **reason 201**: network not found (wrong name, 5 GHz only, or out of range). **reason 2 / 4 / 15**: weak signal or wrong password. **reason 36**: the board dropping its own attempt before a retry; ignore it.
- **`[poll] failed, http -1` / `-11`**: connection or read failure. For the hosted app set `HTTP_TIMEOUT_MS` to 10000: a cold Vercel function can take several seconds to answer.
