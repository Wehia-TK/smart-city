# Access node: gate + P1/P2 parking on one ESP32 (design)

Status: draft, waiting for approval. Date: 2026-11-23. Builds on `2026-11-22-esp32-parking-barrier-design.md`, which is implemented and working end to end.

## Intent

Turn the existing barrier node (`gate-node-01`) into the compound's **access node**: the main gate and both gated lots on one ESP32. Parking spots get real car sensors and red/green LEDs, so the app shows the true state of every gated spot, and all three barriers refuse to close on a car. This is the first of two planned nodes; a later **services node** will cover environment, apartment relays, street/traffic lights and irrigation.

## Goals

- **8 parking spots, 4 in P1 and 4 in P2**, each with a TCRT5000 IR module that detects a car.
- **One red/green LED pair per spot**: red while a car is there, green while it is empty. The LEDs follow the spot's own sensor on the board, so they work with no WiFi ("car only": a reserved but empty spot shows green).
- **The app shows the sensed state** of the 8 spots (cards, 3D map, free counts) within a few seconds (one node poll plus the server's 2 s cache).
- **Three barriers with a car interlock**: the main gate, P1 and P2 each get a TCRT5000 in the road under the arm. An arm never lowers while a car is under it, and goes back up if a car arrives while it is lowering. This runs on the board.
- **Free exit**: each barrier gets a second TCRT5000 on its **inside**, a short way before the arm. A car arriving from inside lifts the arm by itself, with no QR scan and no server round trip; the usual hold and interlock then apply. Cars outside can't reach that sensor, so entry still needs a granted scan.
- **Works with partial hardware**: today only the P1 servo is wired. Unfitted sensors, LEDs or the expander must not break anything, and must never hold an arm up.

## Non-goals

- A custom PCB. Build on a breadboard, then solder onto a perfboard for the demo. A KiCad schematic is kept as documentation only.
- The services node.
- Showing reservations on the LEDs.
- Changing P3, which stays simulated.

## Anti-goals

- An arm lowering onto a car.
- The app showing stale sensor data as if it were live.
- More Redis or Vercel requests per poll than today (the shared Upstash quota keeps the whole app alive).

## Constraints

- ESP32 DevKit V1 30-pin (CH340C), Arduino core **3.3.13** (4.0.0 cannot see WiFi on this board), arduino-cli in the scratchpad, flashing on COM5. Libraries may be downloaded.
- Hosted app on Vercel, serverless, state in Upstash Redis behind `devices.py`'s transport. Polls go over HTTPS with the pinned root CAs, every `POLL_INTERVAL_MS` (2000).
- 23 usable GPIOs. Safety logic stays on the node. Analog pins (GPIO 32-39) should stay free where possible for the services node pattern, but the access node needs no analog inputs.
- TCRT5000 modules (LM393 comparator): digital output, **LOW when an object is detected**, powered from 3.3 V so the output is ESP32-safe.

## Approaches considered

| | How spot states reach the app | Trade-offs |
|---|---|---|
| **A. Inside the existing poll (chosen)** | `GET .../poll?spots=P1-01:1,P1-02:0,...`; the server stores them in the same Redis value as the heartbeat | No extra requests and no extra Redis commands; app lags the spot by at most one poll; offline detection comes free (the value expires) |
| B. Separate POST on change | Board posts only when a spot changes | Slightly faster, but extra requests and lost-report handling (needs periodic resends anyway) |
| C. Write into the main DB blob | `set_spot()` + `commit()` | Ruled out: the poll route deliberately skips the blob reload, and whole-blob writes clash with other writes |

LED driving: an **MCP23017** I2C expander (16 outputs on 2 pins), chosen over two 74HC595s (3 pins) and over one-pin-per-spot complementary wiring (depends on the green LED's forward voltage, hard to explain).

## Design

### Pin plan (ESP32 DevKit V1)

| Function | GPIO | Mode |
|---|---|---|
| Servo P1 / P2 / main gate | D18 / D19 / **D23** (gate moved off D21 to free I2C) | LEDC PWM |
| I2C SDA / SCL to MCP23017 (address 0x20) | D21 / D22 | I2C, 4.7 kΩ pull-ups to 3.3 V if the module lacks them |
| Barrier IR: gate / P1 / P2 | D25 / D26 / D27 | `INPUT_PULLUP` |
| Spot IR P1-01..P1-04 | D32, D33, D13, D14 | `INPUT_PULLUP` |
| Spot IR P2-01..P2-04 | D4, D16, D17, D5 | `INPUT_PULLUP` |
| Exit IR: gate / P1 / P2 | D15 / D34 / D35 | D15 `INPUT_PULLUP`; D34/D35 are input-only with no internal pull-up, so they rely on the module's own pull-up and are only read when listed in `EXITS_FITTED` |
| Spare | D2, D12, VP, VN | (D2 and D12 are boot-strapping pins: leave free) |

Every sensor input uses the internal pull-up, so a **missing sensor reads HIGH = "no car"**: an unfitted interlock never holds an arm up.

MCP23017 outputs (active high, each LED through a resistor to GND): GPA0/1 = P1-01 green/red, GPA2/3 = P1-02, GPA4/5 = P1-03, GPA6/7 = P1-04; GPB0..7 the same for P2-01..04. RESET tied to 3.3 V, A0-A2 to GND, VDD 3.3 V. Resistors: 220 Ω for red; 100-150 Ω for green if it is a true (3 V) green, otherwise 220 Ω.

### Firmware (`firmware/compound-node/`)

- **`spots.h`**: reads the 8 spot inputs every loop with a 300 ms debounce (a state counts only after it has been stable that long), and drives the LEDs on every debounced change. Only spots listed in `SPOTS_FITTED` (config, a list of spot ids) are read and reported; the others stay dark and unreported. If the MCP23017 does not answer at boot, LEDs are disabled with one log line and everything else runs.
- **`barrier.h`** gains an optional interlock pin:
  - the hold timer only starts once the sensor has been clear for 1 s;
  - after lowering, a 1 s window watches the sensor; if it sees a car, the arm goes back up and the hold restarts;
  - the arm never lowers while the sensor sees a car, even past the 15 s cap. The cap still applies once the sensor is clear.
  - **a sensor blocked for more than 60 s is reported as a fault, and the arm stays up** (failing open is the safe side; decided with the user). The fault clears by itself once the sensor reads clear again.
  - **optional exit pin**: a debounced "car" on the exit sensor (300 ms) opens the arm locally, exactly like a granted command, with the default 5 s hold. Only exits listed in `EXITS_FITTED` are read, so a floating unfitted input can never open an arm. Exits are not reported to the server in this step.
- **Network task**: appends `?spots=` with the fitted spots' debounced states to each poll (`1` = car), and `&faults=` with the targets of barriers whose interlock sensor has been blocked for over 60 s (for example `faults=barrier-P1`), omitted when there are none. The spot states are shared between the loop and the network task through a fixed array of bytes (single-byte writes, no lock needed).
- **`config.h` / `config.example.h`**: new pins above, `SPOTS_FITTED`, `MCP23017_ADDR`, and the gate servo on D23.
- Library: **Adafruit MCP23017 Arduino Library** (pulls in Adafruit BusIO).

### Server (`backend/demo_server/`)

- `seed.py`: `LOT_SIZES` P1 and P2 become **4** each; bump `SCHEMA` (re-seeds the demo data once). `DEVICES["gate-node-01"]` gains `"spots": ["P1-01", ..., "P2-04"]`.
- `devices.py`: `touch(device, spots=None)` stores the spot states **in the same value as the heartbeat** (`sc:seen:<device>` becomes JSON `{"ts": ..., "spots": {...}}`), so a poll still costs exactly two Redis commands. New `spot_states(transport, device, clock)` returns the spots only while the node is online (`ONLINE_WINDOW_S`), else `{}`.
- Poll route: parses `spots=`, keeps only ids listed for that device, values `0`/`1`; anything malformed is ignored, never a 400 (a bad sensor string must not cut the node off from commands).
- `/api/parking`: for P1/P2 spots with a live sensor value, `occupied` = the sensor value and `sensor: "live"`. Without one, `occupied` = "a reservation has entered" (today's rule) and `sensor: "offline"`. Random flipping only happens in P3.
- **Barrier faults**: the poll route also parses `faults=` (only that device's barrier targets) and stores them in the same heartbeat value. `/api/parking` adds `barrier_fault: true` to the affected lot, and the gate when the main barrier is at fault. The security console shows a warning line such as "P1 barrier sensor blocked, check the lane". A fault disappears when the node stops reporting it or goes offline.
- **One "effective occupancy" helper** gives that answer, and every server decision uses it, not just the display. In particular, an immediate reservation never gets a spot a car is sensed in. *(Builder-check call: otherwise the app could book a resident into an occupied spot.)*
- **Per-instance cache of the spot states for 2 s**, so `/api/parking` costs at most one Redis GET per 2 s per server instance, however many app viewers are polling. The app may lag a spot by up to one node poll plus 2 s. *(Builder-check call: every viewer polls `/api/parking` every few seconds, so an uncached GET would scale with viewers.)*

### App

- `app/web/three/compound.html` draws 4 spots per gated lot instead of 12 (one row of 4, or 2 x 2, builder's call).
- Nothing else changes: cards and free counts already come from `/api/parking`.

### Docs

- New KiCad schematic `hardware/access-node/` (replaces `hardware/p1-node/`, which shows the dropped 7-segment design), with a PDF copy.
- Firmware README: wiring table, sensor tuning, partial-hardware behaviour. BOM: TCRT5000 x 14 (8 spots, 3 under the arms, 3 exits), MCP23017 x 1, LEDs and resistors; remove the parking HC-SR04s.

### Testing

- Server, by TDD: spot parsing (valid, unknown ids, malformed), storage in the heartbeat value, `/api/parking` overlay for live and offline, P3 still simulated, poll still two Redis commands.
- Firmware: compiles on 3.3.13; bench test with what is fitted (P1 servo now). Interlock checked by hand: cover the sensor during the hold and while lowering.
- End to end on the hosted app: cover a fitted spot sensor and see the app change within a few seconds.

## Left to the builder

Debounce and window values within the ranges above, the 3D layout of the 4 spots, LED resistor values, the exact query string encoding as long as it carries spot ids, and wording of log lines.
