# Smart Compound: System Design

> Status: **v0.2**. Core architecture agreed with the team on 2026-10-11. Decisions marked **[confirm]** still need faculty sign-off. Build order: [build-plan.md](build-plan.md).
> Built on the previous IIC project. Section 8 lists what carries over.

---

## 1. Scope

| Subsystem | Tier | What it does |
|---|---|---|
| **Gate & access control** | Core | Reads QR passes and number plates and opens the barrier. Handles visitors, Uber/Careem, deliveries and school buses. |
| **Smart parking** | Core | Senses each spot. Shows free/occupied in the app and dashboard. |
| **Environmental monitoring** | Core | Temperature, humidity and gas readings. Threshold alerts trigger push notifications. |
| **Unit control** | Core | A resident switches the relays in their unit (lights, fan, AC) from the app. |
| **Street lights** | Secondary | Light sensor plus a schedule. Auto, on or off modes. |
| **Traffic lights** | Secondary | Fixed-cycle controller with safety interlocks on the node. Timing and mode are set from the dashboard. |
| **Irrigation** | Scheduled | Opens valves at set times for set durations. No sensing logic. |
| **Waste collection** | Scheduled | Software only: a collection schedule per zone, with reminders to residents and staff. |

Dropped from IIC: the Watson chatbot (replaced by app forms). Bill payments come back as a **unit account**: courts, memberships, parking reservations and repair fees are posted to one monthly bill per unit. A real payment gateway is out of scope.
Stretch goals: fingerprint access at the pedestrian gate, OTA firmware updates, bin fill-level sensing, and guiding a car from the gate to a free parking spot.

---

## 2. Architecture

### Key decision: nodes connect directly to Azure IoT Hub, with no local Mosquitto broker

The original plan had a local Mosquitto broker plus Azure IoT Hub. That's two messaging systems and a bridge between them. Azure IoT Hub *is* an MQTT broker, so each ESP32 connects straight to it over MQTT/TLS.

- **Gain:** one fewer component to build, host and debug. TLS and per-device authentication come with IoT Hub for free, which covers most of the "security" bonus. Device twins hold the schedules, which suits the irrigation, lights and traffic subsystems well. And it gives the cloud requirement a clear, central role.
- **Cost:** remote features (app control, gate decisions) need internet access. This is acceptable because all safety logic and schedules run on the nodes and are stored in their flash memory, so they keep working offline (Section 5).
- **Cost:** the free F1 tier allows 8,000 messages a day, metered in 0.5 KB chunks. Section 4.4 budgets for this.

```mermaid
flowchart LR
  subgraph Edge["Compound (edge)"]
    G[gate-01<br/>barrier + IR beam]
    P[parking-01<br/>ultrasonic x N]
    E[env-01/02<br/>DHT22 + gas]
    U[unit-101/102<br/>relays]
    L[lights-01<br/>street lights + LDR]
    T[traffic-01<br/>traffic lights]
    I[irrigation-01<br/>valve relays]
    CAM[gate camera agent<br/>laptop/RPi/ESP32-CAM]
  end

  subgraph Azure
    HUB[(Azure IoT Hub<br/>MQTT, twins, direct methods)]
    API[Flask API<br/>App Service]
    DB[(PostgreSQL)]
    BLOB[(Blob Storage<br/>gate snapshots)]
    VIS[Azure AI Vision<br/>Read OCR]
    WEB[Flutter web dashboard<br/>Static Web Apps]
  end

  FCM[Firebase Cloud Messaging]
  APP[Flutter mobile app]

  G & P & E & U & L & T & I <-->|MQTT over TLS| HUB
  HUB -->|telemetry stream| API
  API -->|direct methods, twin updates| HUB
  CAM -->|HTTPS JPEG snapshot| API
  API --> VIS
  API --> DB
  API --> BLOB
  API --> FCM --> APP
  APP <-->|REST + JWT| API
  WEB <-->|REST + JWT| API
```

### Components

| Component | Tech | Notes |
|---|---|---|
| Nodes | ESP32 + Arduino framework + Azure SDK for C (Arduino library) | Developed in **Wokwi** first. The same firmware is flashed to real boards for the demo. |
| Gate camera agent | Python + OpenCV on a laptop with a webcam. Swap in an ESP32-CAM later. | Uploads one snapshot when motion is detected, at most 1 frame every 2 s. It does no image recognition itself. |
| Backend | Flask, SQLAlchemy, `azure-eventhub` (telemetry), `azure-iot-hub` (commands/twins), `firebase-admin` (push) | One app. A background thread reads telemetry from IoT Hub's built-in event endpoint. Needs App Service **B1** (Always On) so the telemetry reader never sleeps. |
| Database | Azure Database for PostgreSQL (flexible, B1ms) **[confirm credits]** | Sensor readings go in an ordinary table with a (device, time) index. No separate time-series database. |
| Plate OCR | Azure AI Vision Read (F0: 5,000 calls a month) | Supports Arabic. No model training. Fallback: EasyOCR. See Section 6. |
| Clients | Flutter mobile app (built on the recovered IIC app) and Flutter web dashboard **[confirm]** | Both use the same API, models and widgets. |
| Push | Firebase Cloud Messaging | Already wired into the IIC app. Needs our own Firebase project. |

Live updates: the dashboards **poll** every 5 s. This is simpler than WebSockets and fast enough for the demo. Events that matter right away (a delivery at the gate, a gas alert) go out as push notifications.

---

## 3. Devices

| Device ID | Hardware (Wokwi to real board) | Sends | Receives | Logic on the node (works offline) |
|---|---|---|---|---|
| `gate-01` | Servo barrier, IR beam / HC-SR04, button for the guard | `vehicle_present`, `barrier_state` | Method `openGate {reason, holdS}` | Barrier closes automatically after `holdS`, but **never while the beam is blocked**. Guard button opens it locally. |
| `parking-01` | 4–6 × HC-SR04 | `spot_changed {spot, occupied}` | Twin: `thresholdCm` | Readings must be stable for 2 s before a change is reported, and only changes are sent. |
| `env-01`, `env-02` | DHT22, MQ-135 on **ADC1**. Wokwi: a potentiometer stands in for the gas sensor. | `env {tempC, humPct, gasPpm}` | Twin: `thresholds`, `intervalS` | A local buzzer/LED sounds when gas is over the threshold. Readings are sent every 5 min or when they change by more than a set delta. |
| `unit-101`, `unit-102` | 4-channel relay | `relay_state` | Method `setRelay {ch, on}` | Relay states are saved to flash and restored after a reboot. |
| `lights-01` | LEDs/relay, LDR on **ADC1** | `lights_state` | Twin: `mode` (auto/on/off), `onBelowLux`, `schedule` | Auto mode uses the LDR with hysteresis. Off-hours come from the schedule. |
| `traffic-01` | 2 × RGY LEDs (2-way intersection) | `phase` (when it changes) | Twin: `mode` (normal/flash/off), `greenS`, `yellowS`, `allRedS` | **Interlocked state machine** (Section 5). |
| `irrigation-01` | 2 × relay/valve | `valve_state`, optional `soilPct` (display only) | Twin: `schedule`. Method `runNow {zone, min}` | Schedule saved to flash. Hard `maxRunMin` cutoff. |
| *(none)* | | | | Waste collection is software only. |

All nodes: time from NTP, needed for schedules and IoT Hub SAS tokens. A heartbeat every 5 min, sent as a twin reported property `lastSeen` so it doesn't count against the message quota. `fwVersion` is reported in the twin.

---

## 4. Messaging (IoT Hub)

IoT Hub has fixed MQTT topics, so instead of a topic tree we define **message types** and use the three IoT Hub mechanisms:

| Mechanism | Direction | Used for |
|---|---|---|
| **Device-to-cloud messages** (`devices/{id}/messages/events/`) | Node to cloud | Telemetry and events |
| **Direct methods** | Cloud to node, synchronous, with a reply | Commands that need an immediate yes/no: `openGate`, `setRelay`, `runNow` |
| **Device twin** (desired/reported properties) | Both ways, kept when the node is offline | Configuration and schedules (desired), current state and heartbeat (reported) |

### 4.1 Telemetry/event envelope

```json
{ "v": 1, "type": "event", "name": "spot_changed",
  "ts": "2026-10-11T12:00:00Z",
  "data": { "spot": "A3", "occupied": true } }
```

- `type` is one of `telemetry`, `event` or `alert`. It's also set as an application property so it can be used for routing later.
- Keep each message **under 512 bytes**, the F1 metering unit.

### 4.2 Direct method replies

```json
{ "status": 200, "payload": { "ok": true, "state": "open" } }
```

If a node is offline, IoT Hub returns 404. The API then answers `503 device offline`, and the UI shows it.

### 4.3 Twin example (irrigation)

```json
"desired": {
  "schedule": { "enabled": true,
    "zones": [ { "zone": 1, "times": ["06:00", "18:00"], "durationMin": 10 } ] },
  "maxRunMin": 30
}
```

The node checks that values are within allowed bounds, saves them to flash, and echoes what it actually applied in `reported`.

### 4.4 F1 message budget (8,000 a day)

| Source | Estimate per day |
|---|---|
| Environment, 2 nodes, every 5 min plus changes | ~800 |
| Parking spot changes | ~300 |
| Gate, lights, traffic, irrigation, unit events | ~600 |
| **Total** | **~1,700**. Plenty of headroom. Heartbeats go in twin updates, which don't count as messages. |

If the demo needs faster updates, switch to S1 (~$25/month) for the final month only.

---

## 5. Safety and running offline (on the nodes)

- **Traffic lights:** the controller is a fixed state machine `NS_GREEN → NS_YELLOW → ALL_RED → EW_GREEN → EW_YELLOW → ALL_RED`. No state has both directions green, so no command can make that happen. Twin values are limited (green 5–120 s, yellow 3–6 s, all-red ≥ 1 s). Mode `flash` shows flashing yellow. If the config is invalid or the node reboots, it starts in **flash**. Commands only change *parameters*, never individual lights.
- **Irrigation:** each valve has a hard `maxRunMin` timer on the node. `runNow` is limited to that maximum. Schedules run from flash memory with no network.
- **Gate:** auto-closes after `holdS` and never closes while the beam is blocked. The guard button works with no network.
- **Gas:** the local alarm doesn't wait for the cloud.
- **Analog inputs:** ADC1 pins only (GPIO 32–39), because ADC2 doesn't work while WiFi is on. The gas sensor and LDR are calibrated once and the calibration is stored in the twin.

---

## 6. Gate and access control

Two ways to identify a vehicle: **QR** (reliable, the main path) and **plate recognition** (proof of concept, with measured accuracy).

```mermaid
sequenceDiagram
  participant Cam as Camera agent
  participant API as Flask API
  participant Vis as Azure AI Vision
  participant DB as PostgreSQL
  participant Hub as IoT Hub
  participant Gate as gate-01
  participant App as Resident app

  Cam->>API: POST /api/v1/gate/frames (JPEG, device key)
  API->>API: decode QR (OpenCV)
  alt QR found
    API->>DB: look up pass by QR token
  else no QR
    API->>Vis: Read OCR
    Vis-->>API: text lines
    API->>API: normalize to Egyptian plate format
    API->>DB: plate in resident vehicles / active passes?
  end
  alt allowed
    API->>Hub: direct method openGate
    Hub->>Gate: openGate {holdS: 10}
    Gate-->>Hub: {ok: true}
  else unknown
    API->>App: push "unknown vehicle at gate" (to security staff)
  end
  API->>DB: insert gate_event (method, text, confidence, decision, snapshot)
```

- **Pass types** (from IIC): `visitor` (default 24 h, resident can extend, shorten or revoke), `ride` (Uber/Careem, short window), `delivery` (resident approves by push, the old *respondToDelivery* flow), `school_bus` (repeats on school days, added by an admin), `service`.
- **Egyptian plates are a real accuracy risk.** They mix Arabic letters with Arabic-Indic digits. Plan: run Azure Vision Read on the whole frame → keep text matching the plate pattern → convert Arabic-Indic digits to Western and map letter variants → fuzzy-match (edit distance ≤ 1) against known plates. Report accuracy on a fixed test set of ~50 images, including the IIC sample plates if we can find them. Only add a plate-detection crop step (pretrained YOLO) if the accuracy is poor.
- **Fallback:** a guard can always open the gate from the dashboard or the physical button. Every opening is logged.

---

## 7. Data model

The IIC ERD extended to the new subsystems. Payments are dropped. Visitors, Permissions, SchoolBus and rides are merged into one `access_passes` table.

```mermaid
erDiagram
  UNITS ||--o{ RESIDENTS : houses
  RESIDENTS ||--o{ FAMILY_MEMBERS : has
  RESIDENTS ||--o| USERS : "logs in as"
  RESIDENTS ||--o{ VEHICLES : owns
  RESIDENTS ||--o{ ACCESS_PASSES : issues
  ACCESS_PASSES ||--o{ GATE_EVENTS : "matched by"
  VEHICLES ||--o{ GATE_EVENTS : "matched by"
  RESIDENTS ||--o{ DELIVERIES : receives
  UNITS ||--o{ DEVICES : "unit control"
  DEVICES ||--o{ SENSOR_READINGS : reports
  DEVICES ||--o{ PARKING_SPOTS : senses
  DEVICES ||--o{ ALERTS : raises
  DEVICES ||--o{ SCHEDULES : follows
  RESIDENTS ||--o{ INCIDENTS : reports
  UNITS ||--o{ VIOLATIONS : receives
  RESIDENTS ||--o{ SERVICE_REQUESTS : requests
  EMPLOYEES ||--o{ SERVICE_REQUESTS : handles
  USERS ||--o{ PUSH_TOKENS : registers

  UNITS { string unit_code PK }
  RESIDENTS { int id PK  string unit_code FK  string name  string phone  date birth_date  string nationality }
  USERS { int id PK  int resident_id FK  string email  string phone  string password_hash  string role }
  VEHICLES { int id PK  int resident_id FK  string plate_norm  string plate_display }
  ACCESS_PASSES { int id PK  int resident_id FK  string type  string name  string plate_norm  string qr_token  datetime valid_from  datetime valid_to  string recurrence  string status }
  GATE_EVENTS { int id PK  datetime ts  string method  string read_text  float confidence  string decision  int pass_id FK  int vehicle_id FK  string snapshot_url }
  DELIVERIES { int id PK  int resident_id FK  string courier  string status  datetime created_at }
  DEVICES { string device_id PK  string type  string location  string unit_code FK  datetime last_seen  string fw_version }
  SENSOR_READINGS { bigint id PK  string device_id FK  datetime ts  string metric  float value }
  PARKING_SPOTS { string spot_id PK  string device_id FK  string zone  bool occupied  datetime updated_at }
  ALERTS { int id PK  string device_id FK  string kind  string severity  datetime ts  bool acknowledged }
  SCHEDULES { int id PK  string subsystem  string device_id FK  json config  datetime updated_at }
  INCIDENTS { int id PK  int resident_id FK  string description  datetime ts }
  VIOLATIONS { int id PK  string unit_code FK  string category  string description  float fee }
  SERVICE_REQUESTS { int id PK  int resident_id FK  int employee_id FK  string service_type  date requested_for  string status }
  EMPLOYEES { int id PK  string name  string job_title  string phone }
  PUSH_TOKENS { int id PK  int user_id FK  string fcm_token }
```

Waste collection uses `SCHEDULES` with `subsystem = 'waste'` and no device. The `SCHEDULES` table is the source of truth. The API copies each change into the device's twin.

---

## 8. API (Flask, `/api/v1`)

**Compatibility rule:** the recovered app's endpoints keep **the same paths, request bodies and response formats**. For example, `login` returns the raw token string or `failure`, and the token is sent as a raw `Authorization` header. The old screens then work by changing only the base URL. New endpoints use JSON and `Authorization: Bearer <jwt>`. The API accepts both header styles.

Roles: `admin`, `security` (gate staff), `resident`. Camera agent: `X-Device-Key`.

### 8.1 Carried over from IIC (app compatibility)

| Endpoint | Body | Role | Note |
|---|---|---|---|
| `POST /login` | `{email, password}` | — | Returns the token string |
| `POST /register/unitAndPhone` | `{phone, unitNumber}` | — | Sends an OTP. **Development: OTP is logged, not sent by SMS** **[confirm]** |
| `POST /register/validateOTP` | `{otp, phone}` | — | Returns a temporary token |
| `POST /register/registerUser` | `{phone, username, email, password}` | temporary token | |
| `POST /forgotPassword/unitAndPhone`, `/validateOtp`, `/resetPassword` | same as the app | — / temporary token | |
| `POST /endSession` | — | any | Logout |
| `GET /cars` | — | resident | Resident's vehicles |
| `GET /visitorsList` | — | resident | Now reads `access_passes` |
| `POST /respondToDelivery` | `{response, orderId}` | resident | |
| `POST /reportIncident` | `{description}` | resident | |
| `POST /reportViolation` | `{description, category, unitCode}` | security/admin | |
| `POST /requestService` | `{serviceType, dateOfRequest}` | resident | |
| `POST /qr/generate` | `{}` | resident | Resident's own gate QR |
| ~~`/sendText`, `/payService`, `/payMaintenance`~~ | | | Dropped |

### 8.2 New

| Area | Endpoints |
|---|---|
| Passes | `POST /passes` (visitor/ride/delivery), `PATCH /passes/{id}` (extend/shorten), `DELETE /passes/{id}`, `POST /passes/schoolBus` (admin), `GET /passes/{id}/qr` |
| Gate | `POST /gate/frames` (camera agent), `POST /gate/open` (security), `GET /gate/events?from&to` |
| Deliveries | `POST /deliveries` (security, at the gate: resident gets a push notification), `GET /deliveries` |
| Parking | `GET /parking/spots`, `GET /parking/summary` |
| Environment | `GET /env/latest`, `GET /env/history?device&metric&from&to`, `PUT /env/thresholds` (admin) |
| Unit control | `GET /units/{code}/devices`, `POST /units/{code}/relays/{ch}` `{on}` (resident of that unit only) |
| Lights | `GET/PUT /lights/config` |
| Traffic | `GET/PUT /traffic/config` (values are limited on both server and node) |
| Irrigation | `GET/PUT /irrigation/schedule`, `POST /irrigation/runNow` `{zone, min}` |
| Waste | `GET/PUT /waste/schedule` (sends reminder pushes the day before collection) |
| Alerts | `GET /alerts`, `POST /alerts/{id}/ack` |
| Admin | `GET /devices` (online status, last seen, firmware), `CRUD /residents`, `/units`, `/vehicles`, `/employees` |
| Push | `POST /pushTokens` `{fcmToken}` |

---

## 9. Security (bonus; mostly free with this design)

| Item | How | Cost |
|---|---|---|
| TLS everywhere | IoT Hub requires it. App Service and Static Web Apps use HTTPS. | Free |
| Device identity | A separate SAS key for each device in IoT Hub. Can be revoked per device. | Free |
| User auth + RBAC | JWT carrying a role. A resident can only access their own unit. | ~1 day |
| Passwords | bcrypt hashes. *(IIC's handling is unknown; the old backend is lost.)* | Trivial |
| Secrets | Kept in App Service settings and never committed to git. **The old `env.txt` and `firebase_options.dart` must stay out of git.** | Trivial |
| Camera agent | `X-Device-Key` header, rate-limited | Trivial |
| OTA updates | *Stretch:* twin `desired.fwUrl` → `esp_https_ota` | ~1–2 days |

---

## 10. What carries over from IIC

| IIC asset | Reuse |
|---|---|
| Flutter app (`recovered/`) | Base for the mobile app: login, registration, OTP, password reset, QR, delivery push, incidents, violations, service tickets |
| Use cases and sequence diagrams (SDD draft) | Gate, delivery and visitor flows, now done through app forms instead of the chatbot |
| ERD | The base for Section 7 |
| Endpoint paths and bodies (recovered from the app) | Section 8.1, so the app needs no changes |
| Swagger spec (`nodejs-server-server-generated.zip`) | Reference only. The server is a stub. |
| BRD / SDD templates | Report structure |

---

## 11. Risks

| # | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| 1 | **Two fully featured clients with 2–3 effective people** | High / High | One Flutter codebase for mobile and web. Agree on the core screens first. |
| 2 | Accuracy reading Egyptian plates | High / Medium | QR is the main path. Plates are a proof of concept with a measured accuracy figure. |
| 3 | Azure credit ($100) runs out | Medium / High | B1 App Service + B1ms Postgres ≈ $25–30 a month. Static Web Apps, IoT Hub F1 and Vision F0 are free. Set a budget alert on day 1. |
| 4 | Wokwi to hardware surprises (WiFi, ADC, power) | Medium / Medium | One real ESP32 talking to IoT Hub by **week 2** |
| 5 | Old backend is lost, so the compatibility endpoints are rebuilt from client code | Certain / Low | Paths and bodies are fully known (Section 8.1) |
| 6 | SMS OTP costs money | Medium / Low | Development: OTP logged. Demo: Twilio trial or email OTP **[confirm]** |
| 7 | Internet outage at the demo venue | Low / High | Safety and schedules run on the nodes. Bring a phone hotspot. |

---

## 12. Open questions (for the faculty meeting)

1. Is a direct-to-IoT-Hub design (no local broker) acceptable? It's simpler, but less "edge".
2. Demo format: which subsystems get physical hardware stations?
3. Do we need real SMS OTP, or is a simulated OTP acceptable?
4. Report format and deadlines.
5. Is PostgreSQL on Azure covered by the student credits, or should we use Azure SQL's free tier?
