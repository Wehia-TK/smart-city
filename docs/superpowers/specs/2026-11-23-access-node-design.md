# Access node: main gate + parking P1 on one ESP32 (design)

Status: draft, waiting for approval. Date: 2026-11-23. Builds on `2026-11-22-esp32-parking-barrier-design.md`, which is implemented and working end to end.

## Intent

Turn the existing barrier node (`gate-node-01`) into the compound's **access node**: the main gate and the compound's only gated lot, **P1**, on one ESP32. P1's spots get real car sensors and red/green LEDs, so the app shows the true state of every spot, both barriers refuse to close on a car, and cars leave without scanning. This is the first of two planned nodes; a later **services node** will cover environment, apartment relays, street/traffic lights and irrigation.

## Goals

- **P1 is the only gated lot, with 4 spots**, each with a TCRT5000 IR module that detects a car. Lot **P2 is removed** from the server, the app and the hardware.
- **One red/green LED pair per spot**: red while a car is there, green while it is empty. The LEDs follow the spot's own sensor on the board, so they work with no WiFi ("car only": a reserved but empty spot shows green).
- **The app shows the sensed state** of the 4 spots (cards, 3D map, free counts) within a few seconds (one node poll plus the server's 2 s cache).
- **Two barriers with a car interlock**: the main gate and P1 each get a TCRT5000 in the road under the arm. An arm never lowers while a car is under it, and goes back up if a car arrives while it is lowering. This runs on the board.
- **Free exit**: each barrier gets a second TCRT5000 on its **inside**, a short way before the arm. A car arriving from inside lifts the arm by itself, with no QR scan and no server round trip; the usual hold and interlock then apply. Cars outside can't reach that sensor, so entry still needs a granted scan.
- **Works with partial hardware**: today only the P1 servo is wired. Unfitted sensors or LEDs must not break anything, must never hold an arm up, and must never open one.

## Non-goals

- A custom PCB. Build on a breadboard, then solder onto a perfboard for the demo. A KiCad schematic is kept as documentation only.
- The services node.
- Showing reservations on the LEDs.
- Reporting exits to the server (they don't appear in the gate log in this step).
- Changing P3, the open visitor lot by the main gate, which stays simulated with no hardware.

## Anti-goals

- An arm lowering onto a car.
- An arm opening by itself because a sensor is missing or a wire is loose.
- The app showing stale sensor data as if it were live.
- More Redis or Vercel requests per poll than today (the shared Upstash quota keeps the whole app alive).

## Constraints

- ESP32 DevKit V1 30-pin (CH340C), Arduino core **3.3.13** (4.0.0 cannot see WiFi on this board), arduino-cli in the scratchpad, flashing on COM5. Libraries may be downloaded.
- Hosted app on Vercel, serverless, state in Upstash Redis behind `devices.py`'s transport. Polls go over HTTPS with the pinned root CAs, every `POLL_INTERVAL_MS` (2000).
- 23 usable GPIOs. Safety logic stays on the node.
- TCRT5000 modules (LM393 comparator): digital output, **LOW when an object is detected**, powered from 3.3 V so the output is ESP32-safe.

## Approaches considered

| | How spot states reach the app | Trade-offs |
|---|---|---|
| **A. Inside the existing poll (chosen)** | `GET .../poll?spots=P1-01:1,P1-02:0,...`; the server stores them in the same Redis value as the heartbeat | No extra requests and no extra Redis commands; offline detection comes free (the value expires) |
| B. Separate POST on change | Board posts only when a spot changes | Slightly faster, but extra requests and lost-report handling (needs periodic resends anyway) |
| C. Write into the main DB blob | `set_spot()` + `commit()` | Ruled out: the poll route deliberately skips the blob reload, and whole-blob writes clash with other writes |

LEDs: with P2 gone there are only 8 LEDs, so they go **straight on GPIO pins**. The MCP23017 expander from the earlier draft is no longer needed.

## Design

### Pin plan (ESP32 DevKit V1)

| Function | GPIO | Mode |
|---|---|---|
| Servo main gate / P1 | D21 / D18 (unchanged from today) | LEDC PWM |
| Interlock IR (under the arm): gate / P1 | D25 / D26 | `INPUT_PULLUP` |
| Exit IR (inside the barrier): gate / P1 | D27 / D15 | `INPUT_PULLUP` |
| Spot IR P1-01 / 02 / 03 / 04 | D32 / D33 / D13 / D14 | `INPUT_PULLUP` |
| LEDs P1-01 green / red | D23 / D22 | output, through a resistor to GND |
| LEDs P1-02 green / red | D19 / D4 | output |
| LEDs P1-03 green / red | D16 / D17 | output |
| LEDs P1-04 green / red | D5 / D2 | output (D2 also drives the board's blue LED; the LED and resistor to GND keep it low at boot, which flashing needs) |
| Spare | D12, D34, D35, VP, VN | D12 must stay low at boot: leave it free |

18 of 23 pins used. Every sensor input uses the internal pull-up, so a **missing sensor reads HIGH = "no car"**: an unfitted interlock never holds an arm up, and an unfitted exit sensor never opens one. Resistors: 220 Ω for red; 100-150 Ω for green if it is a true (3 V) green, otherwise 220 Ω.

### Firmware (`firmware/compound-node/`)

- **`spots.h`**: reads the 4 spot inputs every loop with a 300 ms debounce (a state counts only after it has been stable that long), and sets each spot's LEDs on every debounced change. Only spots listed in `SPOTS_FITTED` (config, a list of spot ids) are read and reported; the others stay dark and unreported.
- **`barrier.h`** gains two optional pins:
  - **Interlock pin.** The hold timer only starts once the sensor has been clear for 1 s. After lowering, a 1 s window watches the sensor; if it sees a car, the arm goes back up and the hold restarts. The arm never lowers while the sensor sees a car, even past the 15 s cap; the cap still applies once the sensor is clear. **A sensor blocked for more than 60 s is reported as a fault, and the arm stays up** (failing open is the safe side; decided with the user). The fault clears by itself once the sensor reads clear.
  - **Exit pin.** A debounced "car" (300 ms) opens the arm locally, exactly like a granted command, with the default 5 s hold.
- **Network task**: appends `?spots=` with the fitted spots' debounced states to each poll (`1` = car), and `&faults=` with the targets of barriers whose interlock sensor has been blocked for over 60 s (for example `faults=barrier-P1`), omitted when there are none. Spot states and faults are shared between the loop and the network task through fixed byte arrays (single-byte writes, no lock needed).
- **`config.h` / `config.example.h`**: the pins above, `SPOTS_FITTED`, and the P2 servo removed.
- No new libraries.

### Server (`backend/demo_server/`)

- `seed.py`: `LOTS` keeps only **P1**, with **4** spots in `LOT_SIZES`; bump `SCHEMA` (re-seeds the demo data once). `DEVICES["gate-node-01"]` becomes `{"modules": ["barrier-gate", "barrier-P1"], "spots": ["P1-01", "P1-02", "P1-03", "P1-04"]}`.
- Everything that mentions P2 goes: reservations, the lot gate, scanner locations, seed data and tests (tests that relied on P2, such as "P1 reservation scanned at P2", are rewritten to keep the same protection, for example a P1 reservation scanned at the main gate).
- `devices.py`: `touch(device, spots=None, faults=None)` stores spot states and faults **in the same value as the heartbeat** (`sc:seen:<device>` becomes JSON `{"ts": ..., "spots": {...}, "faults": [...]}`), so a poll still costs exactly two Redis commands. New `node_state(transport, device, clock)` returns spots and faults only while the node is online (`ONLINE_WINDOW_S`), else empty.
- Poll route: parses `spots=` and `faults=`, keeping only ids and targets listed for that device; anything malformed is ignored, never a 400 (a bad sensor string must not cut the node off from commands).
- **One "effective occupancy" helper**: for P1 spots with a live sensor value, `occupied` = the sensor value and `sensor: "live"`; without one, `occupied` = "a reservation has entered" (today's rule) and `sensor: "offline"`. Every server decision uses it, not just the display: an immediate reservation never gets a spot a car is sensed in. Random flipping only happens in P3.
- **Per-instance cache of the node state for 2 s**, so `/api/parking` costs at most one Redis GET per 2 s per server instance, however many app viewers are polling.
- **Barrier faults**: `/api/parking` marks the affected lot (`barrier_fault: true` on P1) and reports `gate_barrier_fault` for the main gate. The security console shows a warning line such as "P1 barrier sensor blocked, check the lane".

### App

- `app/web/three/compound.html`: P1 draws 4 spots instead of 12, and the P2 lot, its barrier and its label are removed.
- Flutter: the reserve sheet offers P1 only; the security console loses the "Parking P2" scanner location and gains the barrier-fault warning line. Cards and free counts already come from `/api/parking`.
- `docs/demo-guide.md`: step 19 rewritten for one gated lot.

### Docs

- New KiCad schematic `hardware/access-node/` (replaces `hardware/p1-node/`, which shows the dropped 7-segment design), with a PDF copy.
- Firmware README: wiring table, sensor tuning, partial-hardware behaviour. BOM: TCRT5000 x 8 (4 spots, 2 under the arms, 2 exits), 8 LEDs and resistors; remove the P2 servo and the parking HC-SR04s.

### Testing

- Server, by TDD: spot and fault parsing (valid, unknown ids, malformed), storage in the heartbeat value, the occupancy helper for live and offline, reservations avoiding sensed-occupied spots, faults in `/api/parking`, P3 still simulated, no P2 anywhere, poll still two Redis commands.
- Firmware: compiles on 3.3.13; bench test with what is fitted (P1 servo now). Interlock and exit checked by hand: cover the sensors during the hold, while lowering, and from the inside.
- End to end on the hosted app: cover a fitted spot sensor and see the app change within a few seconds.

## Left to the builder

Debounce and window values within the ranges above, the 3D layout of the 4 spots, LED resistor values, the exact query string encoding as long as it carries spot ids and barrier targets, and wording of log lines.
