# Smart Compound: Build Plan

The order of work, with no dates. Each step lists what it depends on and a **Done when** check, so you know when to move on.
Design reference: [system-design.md](system-design.md).

**How to use this plan**

- Work goes in three tracks: **E** = embedded (ESP32/Wokwi), **B** = backend and cloud (Flask/Azure), **A** = apps (Flutter). Steps in different tracks can run at the same time once their dependencies are done.
- Risky steps come early on purpose. If something fails, it's better to find out at step 3 than at step 30.
- Finish a subsystem end to end (node → cloud → app) before starting the next one. A half-built subsystem is worth nothing in the demo.
- ⭐ = a demo checkpoint. At that point there is something working to show your supervisor.

---

## Phase 0: Foundations

| # | Track | Step | Depends on | Done when |
|---|---|---|---|---|
| 0.1 | all | Set up a Git repo: `firmware/`, `backend/`, `app/`, `gate-agent/`, `docs/`. Add a `.gitignore` covering `env.txt`, `.env`, `firebase_options.dart` and `secrets.h`. | — | Repo is pushed and every member can push |
| 0.2 | B | Azure for Students account. Create the resource group and set a **budget alert**. | — | The alert email arrives at 50% of a test budget |
| 0.3 | B | Create the IoT Hub (F1) and register one test device | 0.2 | The device appears in the portal with a connection string |
| 0.4 | E | **Risk check:** one ESP32 sketch that connects to IoT Hub and sends a message, run first in Wokwi and then on a **real ESP32** | 0.3 | The message shows up in `az iot hub monitor-events`, from both Wokwi and the real board |
| 0.5 | E | Same sketch: receive a direct method (toggle an LED) and a twin desired property | 0.4 | Calling the method from the CLI toggles the LED. Changing the twin is printed by the node. |

> If 0.4 fails on the real board (TLS, memory, WiFi), stop and fix it before going further. Everything else depends on it.

---

## Phase 1: Shared skeleton

| # | Track | Step | Depends on | Done when |
|---|---|---|---|---|
| 1.1 | E | **Common firmware library:** WiFi, NTP time, IoT Hub connection with automatic reconnect, message envelope (design §4.1), method/twin handlers, save to flash, 5-min heartbeat in the twin | 0.5 | Two different sketches use the library without copying code |
| 1.2 | B | Flask skeleton: app factory, config from environment variables, SQLAlchemy and migrations, health endpoint | 0.1 | `GET /health` works locally |
| 1.3 | B | Database schema from design §7 plus seed data (units, residents, vehicles, devices, an admin user) | 1.2 | `flask db upgrade` plus the seed script builds a working database |
| 1.4 | B | **Auth:** JWT with roles, accepting both `Bearer` and a raw `Authorization` header. The IIC-compatible endpoints: `login`, register ×3, forgotPassword ×3, `endSession`. OTP is written to the log. | 1.3 | The Postman collection passes for every auth flow |
| 1.5 | B | Telemetry reader: a background thread on IoT Hub's event endpoint that writes to `sensor_readings` and updates `devices.last_seen` | 1.3, 0.4 | A message from the test node appears in the database |
| 1.6 | B | Command helpers: `call_method(device, name, payload)` and `set_desired(device, patch)`, with a 404 from IoT Hub turned into `503 device offline` | 0.5, 1.2 | Toggling the test node's LED from a Flask shell works |
| 1.7 | A | Set up the recovered app: `flutter create` into the recovered source, rebuild `pubspec.yaml` and `globels.dart`, create our own Firebase project, put the base URL in one config file, delete `alice.dart` and the payment screens | 0.1 | The app builds on Android **and** for the web |
| 1.8 | A | Shared API client: token storage, auth header, error handling. Point the login and registration screens at the local Flask. | 1.4, 1.7 | Register → OTP → login works against your own backend ⭐ |
| 1.9 | B | Deploy: Flask to App Service (B1, Always On), Postgres to Azure, secrets in App Settings | 1.5 | The deployed app logs in and receives telemetry from the cloud |

⭐ **Checkpoint 1:** a resident registers in the app, and a simulated node's data shows up in the cloud database.

---

## Phase 2: Core subsystems

Do them in this order. Each one is finished end to end before the next starts.

### 2A: Environmental monitoring (the easiest; it tests the whole pipeline)

| # | Track | Step | Done when |
|---|---|---|---|
| 2A.1 | E | `env` node in Wokwi: DHT22, potentiometer standing in for the gas sensor on **ADC1**, interval + change-delta sending, local gas alarm, thresholds from the twin | Readings arrive. The alarm goes off locally even with WiFi disconnected. |
| 2A.2 | B | `/env/latest`, `/env/history`, `/env/thresholds`. Create an alert and send a push notification when a threshold is crossed. | Raising the potentiometer produces an `alerts` row and a push notification |
| 2A.3 | A | Environment screen: latest values plus a history chart. Alerts list. | The chart updates as the simulator values change |

### 2B: Unit control

| # | Track | Step | Done when |
|---|---|---|---|
| 2B.1 | E | `unit` node: 4 relays, `setRelay` method, state saved to flash and restored on boot, state reported in the twin | Relays survive a reboot in their last state |
| 2B.2 | B | `/units/{code}/devices`, `/units/{code}/relays/{ch}`. A resident can only control their own unit. | Another resident's token gets 403 |
| 2B.3 | A | "My Home" screen with switches showing the real state | Flipping a switch in the app toggles the relay in Wokwi |

### 2C: Gate and access control (the biggest; split into QR first, then plates)

| # | Track | Step | Done when |
|---|---|---|---|
| 2C.1 | E | `gate` node: servo barrier, IR beam/HC-SR04, `openGate {holdS}`, auto-close **blocked while the beam is broken**, guard button | The barrier never closes while the beam is blocked, including with no network |
| 2C.2 | B | Passes: `/passes` CRUD, `/passes/schoolBus`, `/visitorsList`, `/cars`, `/qr/generate`, QR tokens | Postman: create, extend and revoke a visitor pass |
| 2C.3 | — | Camera agent: Python + OpenCV webcam loop, motion trigger, 1 frame every 2 s at most, POST with a device key | Snapshots arrive at the API |
| 2C.4 | B | `/gate/frames`, **QR path:** decode → look up the pass → `openGate` → `gate_events` log. `/gate/open` (manual), `/gate/events`. | Holding a phone QR up to the webcam opens the Wokwi barrier ⭐ |
| 2C.5 | B | Deliveries: `/deliveries` (gate staff) → push to the resident → `/respondToDelivery` → open the gate or refuse | The full delivery flow works with two phones |
| 2C.6 | A | Visitor/ride/delivery forms (replacing the chatbot), visitors list, my cars, QR screen (already exists), delivery approval (already exists) | A resident adds a visitor and the visitor's QR opens the gate |
| 2C.7 | B | **Plate path (proof of concept):** Azure AI Vision Read → filter by plate pattern → normalize Arabic letters/digits → fuzzy match | A plate in the database opens the gate from a photo |
| 2C.8 | B | Accuracy test: ~50 plate images (try to find the IIC samples), a script that reports the accuracy, and the results table for the report | You have a number you can stand behind |

⭐ **Checkpoint 2:** the visitor flow end to end: added in the app → QR at the webcam → barrier opens → event in the gate log.

### 2D: Smart parking

| # | Track | Step | Done when |
|---|---|---|---|
| 2D.1 | E | `parking` node: 4–6 HC-SR04 sensors, a 2-second stability check, sends only on change, threshold from the twin | Moving a Wokwi sensor flips exactly one spot, once |
| 2D.2 | B | Updates `parking_spots` from events. `/parking/spots`, `/parking/summary` | The summary matches the simulator |
| 2D.3 | A | Parking map/grid on the dashboard and in the app | Spots change color within 5 s |

⭐ **Checkpoint 3:** all four core subsystems working in simulation and the cloud. **This is your MVP.** Everything after this is extra.

---

## Phase 3: Secondary and scheduled subsystems

| # | Track | Step | Done when |
|---|---|---|---|
| 3.1 | B | A generic schedules service: `SCHEDULES` table → device twin sync, checking values are in range on the server | One code path is used by lights, traffic and irrigation |
| 3.2 | E | `traffic` node: **interlocked state machine** (design §5), parameters limited to safe ranges, starts in flash mode on a bad config or reboot | Sending an out-of-range or conflicting config can't produce two greens. Write a test for this. |
| 3.3 | B+A | `/traffic/config` and a dashboard control (mode + timings) | Changing the timing in the dashboard changes the Wokwi cycle |
| 3.4 | E | `lights` node: LDR on ADC1 with hysteresis, auto/on/off modes, schedule | Covering the LDR turns the lights on in auto mode |
| 3.5 | B+A | `/lights/config` and a dashboard control | — |
| 3.6 | E | `irrigation` node: scheduled valves, hard `maxRunMin`, `runNow` limited to that maximum | A valve never stays open longer than `maxRunMin`, even if the network drops mid-run |
| 3.7 | B+A | `/irrigation/schedule`, `/irrigation/runNow`, schedule editor | — |
| 3.8 | B+A | Waste: `/waste/schedule`, a daily job that sends reminder pushes the day before collection, a schedule screen | A test schedule for tomorrow triggers a push |

---

## Phase 4: Admin dashboard and remaining app features

| # | Track | Step | Done when |
|---|---|---|---|
| 4.1 | A | Web dashboard shell (Flutter web): role-based navigation for admin/security, deployed to Static Web Apps | The admin sees all subsystems. Security sees the gate only. |
| 4.2 | B+A | Device overview: `/devices` with online/offline status, last seen, firmware version | Stopping a Wokwi node shows it offline within 10 min |
| 4.3 | B+A | Admin management: residents, units, vehicles, employees | — |
| 4.4 | B+A | The IIC extras rewired: incidents, violations, service requests | The old screens work against the new backend |
| 4.5 | A | Make both clients look consistent: core screens polished, secondary ones tidy | — |

---

## Phase 5: Hardware stations (after the faculty meeting decides the demo format)

| # | Track | Step | Done when |
|---|---|---|---|
| 5.1 | E | Pick the stations (suggested: gate, parking, traffic lights, environment) and order any parts not in hand, such as an ESP32-CAM | — |
| 5.2 | E | Wire each station and flash the **same firmware** as in Wokwi. Calibrate the gas sensor and LDR, and save the calibration to the twin. | Each station behaves the same as its simulation |
| 5.3 | E | Optional: ESP32-CAM as the gate camera, replacing the webcam agent | Snapshots from the ESP32-CAM work with no backend changes |
| 5.4 | all | Full rehearsal on the **demo network**, plus a backup hotspot. Safety tests with WiFi turned off. | The whole demo script runs twice without problems |

---

## Phase 6: Documentation and report

You can write these alongside the build, but finish them here.

| # | Step |
|---|---|
| 6.1 | Update the SDD from the IIC template: architecture, sequence diagrams, ERD and API, taken from `system-design.md` |
| 6.2 | Test evidence: Postman collection results, safety-interlock tests, plate accuracy table, F1 message usage |
| 6.3 | User guide and screenshots for each subsystem |
| 6.4 | Final report and presentation slides |

---

## Stretch goals (only after Checkpoint 3 and Phase 5)

- OTA firmware updates through a twin `fwUrl` setting → `esp_https_ota`
- Fingerprint scanner (R307/AS608) at the pedestrian gate
- Guiding a car from the gate to a free parking spot
- Bin fill-level sensor (ultrasonic)
- Live dashboards over WebSockets instead of polling

---

## If you fall behind, cut in this order

1. Stretch goals
2. Plate recognition (2C.7–2C.8): QR alone covers access control
3. Polish on the web dashboard's secondary screens (4.5)
4. Waste reminders (3.8): keep the schedule, drop the push
5. Lights and irrigation become dashboard-only schedules with no node, but **keep traffic lights**, because they show the safety logic on the node
