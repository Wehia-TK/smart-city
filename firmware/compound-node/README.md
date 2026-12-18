# compound-node (ESP32): the access node

One ESP32 that runs the **main gate** and the compound's only gated lot, **P1**:

- both barrier arms lift for a granted QR scan in the app;
- an IR sensor in the road under each arm stops it lowering onto a car;
- an IR sensor on the inside of each barrier lets a leaving car out with no scan;
- P1's four spots each have an IR sensor and an RGB LED (red = taken, green = free), and the app shows which are taken.

Designs: `docs/superpowers/specs/2026-11-22-esp32-parking-barrier-design.md` (the barrier link) and `docs/superpowers/specs/2026-11-23-access-node-design.md` (sensors, LEDs, interlocks). Schematic: `hardware/access-node/`.

> **Status (2026-11-23).** The barrier link works end to end on the hosted app (core 3.3.13, phone hotspot, HTTPS with the pinned root certificate): a granted P1 scan reaches the board within one poll and lifts the P1 servo. The access-node firmware (spots, LEDs, interlocks, exits, fault reporting) compiles but has **not been run on the board yet**: the bench test is next. Only the P1 servo is wired so far; no IR sensors or LEDs yet.

## Setup

Flashing is done with `arduino-cli` (or the Arduino IDE):

1. ESP32 board package **3.3.x**, board **ESP32 Dev Module**.
2. Libraries: **ESP32Servo** and **ArduinoJson** (version 7 or newer).
3. Copy `config.example.h` to `config.h` and fill in WiFi, `SERVER_URL`, the device key, and which sensors are fitted.
4. Upload, then open the serial monitor at **115200**.

| Library | Version that worked |
|---|---|
| ESP32 board package (esp32:esp32) | 3.3.13 (4.0.0 found no WiFi networks at all on our ESP32-D0WD board, so stay on 3.3.x) |
| ESP32Servo | 3.2.1 |
| ArduinoJson | 7.4.3 |

## Wiring

| Function | ESP32 pin | Notes |
|---|---|---|
| Main gate servo (MG90S) | GPIO 21 | signal only; power from the Arduino's 5V pin or a 5 V adapter, GND shared with the ESP32 |
| P1 servo (SG90) | GPIO 18 | signal only |
| IR under the gate arm | GPIO 25 | |
| IR under the P1 arm | GPIO 26 | |
| IR gate exit (inside) | GPIO 27 | |
| IR P1 exit (inside) | GPIO 15 | |
| IR spot P1-01 / 02 / 03 / 04 | GPIO 32 / 33 / 13 / 14 | |
| RGB LED P1-01 green / red leg | GPIO 23 / 22 | each leg: pin â†’ resistor â†’ leg; long leg (common anode) â†’ 3V3 |
| RGB LED P1-02 green / red leg | GPIO 19 / 4 | |
| RGB LED P1-03 green / red leg | GPIO 16 (RX2) / 17 (TX2) | |
| RGB LED P1-04 green / red leg | GPIO 5 / 2 | if an upload won't start, hold BOOT while it says Connecting |

- **IR modules (TCRT5000):** VCC to the ESP32's **3V3** (not 5 V, so the output is safe), GND to GND, DO to the pin above. DO goes LOW when something is in front of the sensor.
- **Spot LEDs:** one 5 mm RGB LED per spot, **common anode** (the ones we have): the long leg to **3V3**, the blue leg left unconnected, and `LED_COMMON_ANODE 1` in `config.h` (a colour lights when its pin is LOW). Each colour leg needs its own resistor: 220 Î© on red, 100-150 Î© (e.g. 120 Î©) on green. For common-cathode LEDs, put the long leg on GND and set `LED_COMMON_ANODE 0`. Keep LEDs off GPIO 12 (it must stay low at boot). `LED_SELF_TEST 1` flashes each spot red then green at boot; `2` loops that test forever for checking the wiring.
- **Servos:** both are SG90s, which easily lift a light model arm (an ice-cream stick). Power them from a **separate 5 V supply of at least 2 A**, never from the ESP32's USB, 5 V or 3V3 pins. Put a 470-1000 ÂµF capacitor across that supply near the servos.
- **Join all the grounds:** servo supply, ESP32, sensors, LED cathodes.
- Spare pins: GPIO 12 (must stay low at boot, leave it free), 34, 35, 36 (VP), 39 (VN). Analog sensors added later must use ADC1 pins (GPIO 32-39), because ADC2 stops working while WiFi is on.

## Fitting sensors one at a time

Every sensor input uses the ESP32's internal pull-up, so an unconnected input reads "no car". On top of that, `config.h` says what is fitted, and nothing else is read:

- `SPOTS_FITTED "P1-01,P1-02"`: the spots with a sensor. Unlisted spots are not reported to the server and their LEDs stay off.
- `INTERLOCK_GATE_FITTED`, `INTERLOCK_P1_FITTED`, `EXIT_GATE_FITTED`, `EXIT_P1_FITTED`: `1` once that sensor is wired.

A missing interlock can never hold an arm up, and a missing exit sensor can never open one.

**Tuning a TCRT5000:** turn its small potentiometer until its onboard LED lights with your model car over (or in front of) the sensor and goes out without it. Dark cars reflect less infrared, so tune with the darkest car you'll use, and keep the demo out of direct sunlight.

**Mounting the sensor under an arm:** it must **not see the arm itself** when the arm is down. Put it beside the arm's path, where a car's body passes but the lowered arm doesn't. If it can see the lowered arm, the board takes the arm for a car and lifts it again every time it comes down. Check this on the bench: lower the arm with no car and make sure the sensor's onboard LED stays off.

**Bench test without sensors:** a jumper from a sensor pin to GND looks exactly like a car. For example, with `SPOTS_FITTED "P1-01"`, touching GPIO 32 to GND for a second turns P1-01's LED red and marks the spot taken in the app.

## How the barriers behave

- **Granted scan:** the arm lifts and holds for 5 s.
- **Car under the arm:** the hold only starts once the lane has been clear for 1 s, so the arm lowers about 6 s after the car has passed. If a car appears under the arm within 1 s of it lowering, it goes straight back up.
- **Sensor stuck on "car":** the arm stays up (failing open is the safe side). After 60 s the board reports a fault in its poll and the security console shows "barrier sensor blocked, check the lane". It clears itself once the sensor reads clear.
- **Exit:** a car arriving at the inside sensor lifts the arm with no scan, and the arm stays up while the car waits there, up to 15 s. An exit sensor that stays covered for 60 s is reported as a fault, like a stuck interlock. Exits are not logged on the server.
- **Reboot with a car under the arm** (for example a power dip when a servo starts): the arm comes back up instead of starting closed, and lowers normally once the lane is clear.
- **No WiFi:** spot LEDs, interlocks and exits keep working; only scans and app updates stop.

## What you should see

```text
[wifi] connected, IP 172.20.10.3
[spot] P1-01 taken
[cmd] barrier-P1 open 5000 ms -> done
[barrier] barrier-P1 up
[ack] a1b2c3d4 ok=1 -> http 200
[barrier] barrier-P1 down
```

Silence between those lines means every poll is succeeding: only failed polls are logged.

## What the server gets

Each poll carries the fitted spots and any stuck barrier sensors, for example `GET /api/device/gate-node-01/poll?spots=P1-01:1,P1-02:0&faults=barrier-P1`. The server keeps them with the node's heartbeat (still two Redis commands per poll) and shows them only while the node is online. When the node goes quiet, P1's spots show as "sensor offline" in the API and fall back to reservation data.

## Azure IoT Hub

With `USE_IOT_HUB 1` in `config.h` the node connects to Azure IoT Hub over MQTT with TLS instead
of polling (`iothub.h`): commands arrive as direct methods and are answered once they have run,
and spot states go out when they change and every 60 s. It needs the **PubSubClient** library
(2.8) and the time from NTP for its token. Get the host, device id and key from
`scripts/iot-device.ps1`; see [`docs/runbooks/onboard-device.md`](../../docs/runbooks/onboard-device.md).
Not yet tried on the board: until then, `backend/tools/device_simulator.py` speaks the same
protocol.

## Laptop vs cloud

- Laptop: `SERVER_URL` is `http://<laptop-ip>:5000`. The default device key `demo-device-key` works.
- Hosted: use an `https://` URL with no trailing slash, set `SC_DEVICE_KEYS=gate-node-01=<long random key>` on the server, and put the same key in `config.h`. Paste the server's root certificate into `ROOT_CA`. `ALLOW_INSECURE_TLS` skips certificate checks and is a demo-only shortcut.
- **Hosted app: polling uses the app's shared Redis quota.** Each poll is two Redis commands. If the free-tier command limit runs out, logins and scans fail too, not just the barrier. Use `POLL_INTERVAL_MS` 2000 or more and `HTTP_TIMEOUT_MS` 10000 for the hosted app.
- Networking runs in its own task, so a slow or unreachable server cannot delay the barriers: `loop()` only runs the spots and barriers and never waits on the network.

## Adding a module

Write a header like `barrier.h` or `spots.h` with an `update()` (and a command method if the server drives it), register its target name in `DEVICES` in `backend/demo_server/seed.py`, and call it from `runCommand()` and `loop()`.

## Troubleshooting WiFi

The serial log lists every network the board can see at boot, then logs each disconnect with a reason code.

- **`0 networks visible`**: try ESP32 core 3.3.x. Core 4.0.0 saw nothing on our board while 3.3.13 did.
- **Your network listed at -85 dBm or weaker**: too far. The board connects sometimes, then drops. Move it closer, or run a 2.4 GHz hotspot next to it (a phone with "Maximize Compatibility" on, or Windows Mobile hotspot on the 2.4 GHz band). An iPhone only broadcasts its hotspot while the Personal Hotspot screen is open.
- **reason 201**: network not found (wrong name, 5 GHz only, or out of range). **reason 2 / 4 / 15**: weak signal or wrong password. **reason 36**: the board dropping its own attempt before a retry; ignore it.
- **`[poll] failed, http -1` / `-11`**: connection or read failure. For the hosted app set `HTTP_TIMEOUT_MS` to 10000: a cold Vercel function can take several seconds to answer.
