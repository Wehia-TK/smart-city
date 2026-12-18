# Access Node Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One ESP32 runs the main gate and the only gated lot, P1 (4 sensed spots with red/green LEDs), with car interlocks and free exit on both barriers, and the app shows the real spot states.

**Architecture:** P2 is removed from server, app and docs. The node sends spot states and barrier faults inside its existing poll; the server keeps them in the heartbeat Redis value (still two Redis commands per poll), caches them 2 s per instance, and derives "effective occupancy" for `/api/parking` and reservations. Firmware reads debounced IR inputs, drives LEDs and barrier interlocks locally, and reports through the network task.

**Tech Stack:** Python 3 / Flask / pytest; Flutter (Dart) and the three.js map in `app/web/three/compound.html`; ESP32 Arduino core 3.3.13 via arduino-cli; KiCad 10 CLI.

**Spec:** `docs/superpowers/specs/2026-11-23-access-node-design.md`

## Global Constraints

- Only gated lot: **P1**, 4 spots `P1-01`..`P1-04`. **P3** stays as the simulated open lot. No `P2` anywhere in server, app, tests or seed data.
- `DEVICES["gate-node-01"] = {"modules": ["barrier-gate", "barrier-P1"], "spots": ["P1-01", "P1-02", "P1-03", "P1-04"]}`.
- Poll query: `spots=P1-01:1,P1-02:0,...` (`1` = car) and optional `faults=barrier-gate,barrier-P1`. Malformed or unknown entries are ignored; the poll never returns 400 because of them.
- A poll still costs exactly **two** Redis commands (LPOP + SET). `/api/parking` costs at most one Redis GET per 2 s per instance (cache).
- Node state is live only while the node polled within `ONLINE_WINDOW_S` (5 s); otherwise spots fall back to "a reservation has entered" with `sensor: "offline"`, and faults are empty.
- Firmware pins: servos gate D21, P1 D18; interlock IR gate D25, P1 D26; exit IR gate D27, P1 D15; spot IR P1-01..04 D32, D33, D13, D14 (all `INPUT_PULLUP`, LOW = car); LEDs green/red P1-01 D23/D22, P1-02 D19/D4, P1-03 D16/D17, P1-04 D5/D2.
- Debounce 300 ms for spot and exit inputs; interlock clear-time 1 s before the hold starts; 1 s re-open window after lowering; fault after 60 s blocked, arm stays up; hold cap 15 s never applied while blocked.
- ESP32 core **3.3.13**, sketch compiled with `arduino-cli compile --fqbn esp32:esp32:esp32`.

## Review Focus

- A stale app or scanner still sending `location: "P2"` (or any unknown location) must get a 400 and queue nothing; it must not fall through to opening the main gate.
- A malformed `spots=`/`faults=` string (garbage, unknown ids, duplicates, values other than 0/1) is ignored and the poll still returns 200 with its commands.
- An immediate P1 reservation when every unreserved spot is sensed occupied returns 409 instead of handing out an occupied spot.
- When the node goes offline, `/api/parking` stops showing its spot values and faults within `ONLINE_WINDOW_S` + cache time, and marks spots `sensor: "offline"`.
- An unfitted exit sensor (pin pulled up) never opens an arm, and an unfitted interlock never holds one up.

## File Structure

- Modify `backend/demo_server/seed.py`: P1-only lots and sizes, device spots, seed reservation moved to P1, `SCHEMA` bump.
- Modify `backend/demo_server/devices.py`: heartbeat value carries spots and faults; `node_state()`; poll-query parsing helper.
- Modify `backend/demo_server/app.py`: unknown scanner locations rejected; poll parses spots/faults; occupancy helper + cache; `/api/parking` and reservations use it; faults exposed.
- Tests: update `tests/test_devices.py`, `tests/test_device_api.py`, `tests/test_gate_barrier.py`; create `tests/test_parking_sensors.py`.
- Modify `app/lib/screens/resident/parking_tab.dart`, `app/lib/screens/security_shell.dart`, `app/web/three/compound.html`, `docs/demo-guide.md`.
- Create `firmware/compound-node/spots.h`; modify `barrier.h`, `compound-node.ino`, `config.example.h`, `README.md`; the user's git-ignored `config.h` gets the same new keys.
- Create `hardware/access-node/` (generator in scratchpad, `.kicad_sch` + PDF); delete `hardware/p1-node/`. Modify `docs/hardware-bom.md`.

---

### Task 1: P1-only lots on the server

**Files:**

- Modify: `backend/demo_server/seed.py` (lines ~62-71 constants, ~248-256 seed reservation, `SCHEMA` at line 17)
- Modify: `backend/demo_server/app.py` (`gate_scan` ~line 425, `reserve_spot` error text ~line 817)
- Test: `backend/demo_server/tests/test_gate_barrier.py`, `tests/test_devices.py`, `tests/test_device_api.py`

**Interfaces:**

- Produces: `LOTS == {"P1": ...}`, `LOT_SIZES == {"P1": 4, "P3": 32}`, `DEVICES` as in Global Constraints, `SCHEMA = 7`. `gate_scan` accepts `location` in `{None, "gate", "clubhouse", "P1"}` only.

- [ ] **Step 1: Write failing tests** (in `test_gate_barrier.py` unless noted):
  - `test_p2_is_gone`: `POST /api/parking/reservations {"lot": "P2"}` as Omar returns 400; `GET /api/parking` lots ids are exactly `["P1", "P3"]`; P1 has `total == 4`.
  - `test_unknown_scanner_location_is_rejected`: scanning a valid member QR with `location` `"P2"` and `"nowhere"` returns 400 and `take_commands` is `[]`.
  - Replace the P2 parametrize in `test_granted_lot_scan_queues_that_barrier` with P1 only; replace `test_wrong_lot_scan_queues_nothing` with `test_p1_reservation_at_main_gate_queues_nothing` (P1 reservation QR scanned at `"gate"` is denied, no command).
  - `test_devices.py::test_device_for_target`: `barrier-gate`, `barrier-P1` map to `gate-node-01`; `barrier-P2` is `None`. `test_device_api.py`: use `barrier-P1` where it used `barrier-P2`.
- [ ] **Step 2: Run** `python -m pytest backend/demo_server/tests -q`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement.** Seed reservation `r-seed1` moves to `P1-03` (and the loop clearing its occupancy follows). `gate_scan` returns `400 {"error": "Unknown scanner location"}` for any other location, before deciding anything. `reserve_spot` error text becomes `"Choose P1"`. Update the comment blocks mentioning P2.
- [ ] **Step 4: Run the suite.** Expected: all PASS.
- [ ] **Step 5: Commit** `P1 is the only gated lot (4 spots); reject unknown scanner locations`

### Task 2: Node state in the heartbeat

**Files:**

- Modify: `backend/demo_server/devices.py`, `backend/demo_server/app.py` (`device_poll`)
- Test: `backend/demo_server/tests/test_devices.py`, `tests/test_device_api.py`

**Interfaces:**

- Produces (`devices.py`):
  - `parse_node_report(device: str, spots_q: str | None, faults_q: str | None) -> tuple[dict[str, bool], list[str]]`: keeps only the device's `spots` ids and `modules` targets; ignores everything else.
  - both transports: `touch(device, spots=None, faults=None)`; `last_seen(device) -> float | None` unchanged in meaning; new `report(device) -> dict` returning `{"ts": float, "spots": {...}, "faults": [...]}` or `{}`.
  - `node_state(transport, device, clock=time.time) -> dict` = `report()` when online, else `{"spots": {}, "faults": []}`.
- `device_poll` calls `transport.take_commands(device)` after recording the report, still one SET (Redis: `SET sc:seen:<device> <json> EX 30`).

- [ ] **Step 1: Write failing tests:**
  - `test_parse_node_report`: `("gate-node-01", "P1-01:1,P1-02:0,P9-01:1,junk,P1-03:7", "barrier-P1,barrier-P2,x")` gives `({"P1-01": True, "P1-02": False}, ["barrier-P1"])`; `(…, None, None)` gives `({}, [])`.
  - parametrized over both transports: `test_touch_stores_spots_and_faults_with_heartbeat` (report has ts, spots, faults; `last_seen` equals ts) and `test_node_state_empty_when_offline` (clock +6 s gives empty spots and faults).
  - `test_redis_poll_is_two_commands`: a counting fake `redis_call`; one `take_commands` with a report issues exactly 2 calls (LPOP, SET).
  - `test_device_api.py::test_poll_records_spots_and_faults`: `GET /api/device/gate-node-01/poll?spots=P1-01:1&faults=barrier-P1` with the key returns 200 and `node_state` shows them; `test_poll_ignores_malformed_report`: `?spots=%%%&faults=;;` still 200 with queued commands delivered.
- [ ] **Step 2: Run** the two test files. Expected: FAIL.
- [ ] **Step 3: Implement.** `take_commands(device, spots=None, faults=None)` passes the report to `touch`, so the poll keeps one SET. Old plain-number `sc:seen` values (from before this change) read as `{"ts": float(value)}`.
- [ ] **Step 4: Run the suite.** Expected: PASS.
- [ ] **Step 5: Commit** `Node reports spot states and barrier faults inside its poll`

### Task 3: Effective occupancy, cache, faults in the API

**Files:**

- Modify: `backend/demo_server/app.py` (`parking()` ~line 741, `reserve_spot()` ~line 845)
- Test: Create `backend/demo_server/tests/test_parking_sensors.py`

**Interfaces:**

- Consumes: Task 2's `node_state`.
- Produces (`app.py`): `NODE_CACHE_S = 2`; `cached_node_state() -> dict` (per-instance, keyed by device, refreshed after 2 s); `effective_spot(s: dict, held: dict, node: dict) -> tuple[bool, str]` returning `(occupied, sensor)` with sensor `"live" | "offline" | "simulated"`. `/api/parking` spots gain `sensor`; lot P1 gains `barrier_fault: bool`; top level gains `gate_barrier_fault: bool`.

- [ ] **Step 1: Write failing tests** (fresh `seed_data()` and `MemoryTransport` per test, like `test_gate_barrier.py`):
  - `test_live_sensor_drives_p1_spots`: node touched with `{"P1-01": True}` gives P1-01 `occupied` True, `sensor` "live", and P1 `free` counts it.
  - `test_offline_node_falls_back`: never touched gives P1 spots `sensor` "offline", `occupied` only for an entered reservation.
  - `test_p3_still_simulated`: P3 spots report `sensor` "simulated"; P1 spots never flip randomly (monkeypatch `random.random` to 0.0 and call `/api/parking` twice).
  - `test_reservation_skips_sensed_occupied_spot`: P1-01..03 sensed occupied, an immediate reservation gets `P1-04`; with all four sensed occupied it returns 409.
  - `test_barrier_faults_exposed`: faults `["barrier-P1", "barrier-gate"]` give `barrier_fault` True on P1 and `gate_barrier_fault` True; none gives both False.
  - `test_parking_uses_cache`: with a counting transport, two `/api/parking` calls within 2 s read the node state once.
- [ ] **Step 2: Run** `python -m pytest backend/demo_server/tests/test_parking_sensors.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** `effective_spot` and use it in both `parking()` and `reserve_spot()`. Random flipping only for zones in `OPEN_LOTS`. The cache uses `time.time()`; tests reset it through a module-level dict they can clear.
- [ ] **Step 4: Run the whole suite.** Expected: PASS.
- [ ] **Step 5: Commit** `Parking uses live spot sensors; bookings avoid sensed cars; barrier faults in the API`

### Task 4: App and docs follow one gated lot

**Files:**

- Modify: `app/lib/screens/resident/parking_tab.dart` (lines ~9, ~132, ~311), `app/lib/screens/security_shell.dart` (~89, ~143, ~238), `app/web/three/compound.html` (lot rectangle ~155, spots ~709-717, lot barriers ~748, routes ~827 and ~963-970, camera targets ~1636), `docs/demo-guide.md` (step 19 and the "Real barriers" section)

**Interfaces:**

- Consumes: Task 3's `barrier_fault` / `gate_barrier_fault` from `/api/parking`.

- [ ] **Step 1: Flutter.** Reserve sheet shows only P1 (one full-width `_LotOption`); section title "Reserved spots in P1". Security console drops the P2 chip and the `'P2'` result case; it fetches `/api/parking` with the existing refresh and shows a red warning line "P1 barrier sensor blocked, check the lane" / "Main gate sensor blocked, check the lane" while the flag is set.
- [ ] **Step 2: 3D map.** P1 draws 4 spots (`spotId('P1', i)` for i < 4, one row centred in the lot); remove the P2 lot surface, spots, barrier, label, the market-to-P2 route and the P2 camera target. Routes that only served P2 (`P2_STOPS`) stay if other traffic uses them; otherwise remove them.
- [ ] **Step 3: Verify.** Run `flutter analyze` in `app/` (expect no new issues), `flutter build web --release`, then `python backend/demo_server/app.py` and check in the built-in browser at `http://localhost:5000` that the reserve sheet shows P1 only, the scanner has no P2 chip, and the 3D map shows 4 P1 spots and no P2.
- [ ] **Step 4: Demo guide.** Step 19 uses P1 only: the "wrong lot" demonstration becomes "scan the P1 parking QR at the main gate → denied". Add the exit sensor and interlock behaviour to "Real barriers".
- [ ] **Step 5: Commit** `App and demo guide: P1 is the only gated lot; show barrier sensor faults`

### Task 5: Firmware: spot sensors, LEDs, interlock, exit, faults

**Files:**

- Create: `firmware/compound-node/spots.h`
- Modify: `firmware/compound-node/barrier.h`, `compound-node.ino`, `config.example.h`; the git-ignored `config.h` gets the same new keys with the user's values kept.

**Interfaces:**

- Produces:
  - `spots.h`: `struct SpotConfig { const char* id; uint8_t sensorPin, greenPin, redPin; };` `class Spots { void begin(const SpotConfig* cfg, size_t n, const char* const* fitted, size_t nFitted); void update(); size_t report(char* out, size_t len) const; };` `report` writes `P1-01:1,P1-02:0` for fitted spots only.
  - `barrier.h`: `begin(uint8_t servoPin, const char* target, int8_t interlockPin = -1, int8_t exitPin = -1)`; `bool faulted() const`; existing `open/update/handles/isOpen` unchanged in signature.
  - `config.example.h`: `PIN_BARRIER_GATE 21`, `PIN_BARRIER_P1 18`, `PIN_INTERLOCK_GATE 25`, `PIN_INTERLOCK_P1 26`, `PIN_EXIT_GATE 27`, `PIN_EXIT_P1 15`, `SPOT_PINS` table per Global Constraints, `SPOTS_FITTED` (default `{}` = none fitted), `INTERLOCKS_FITTED` and `EXITS_FITTED` as 0/1 flags per barrier (default 0). Remove `PIN_BARRIER_P2`.
- Network task builds the poll URL with `?spots=` (from `Spots::report`) and `&faults=` (targets of `faulted()` barriers, omitted when empty).

- [ ] **Step 1: Implement `spots.h`**: per fitted spot, a 300 ms debounce on the pin (LOW = car), then green LED for free, red for car; unfitted spots keep both LEDs off and are not read.
- [ ] **Step 2: Extend `barrier.h`** with the interlock and exit rules from Global Constraints. Unfitted pins (`-1`, or flag 0) are never read. Use `millis()` only; no `delay()`.
- [ ] **Step 3: Wire it in `compound-node.ino`**: two barriers (drop P2), `Spots` updated every loop before barriers; the shared spot report and fault list are fixed `char` buffers written by `loop()` and copied by the network task.
- [ ] **Step 4: Compile.** Run `arduino-cli compile --fqbn esp32:esp32:esp32 firmware/compound-node`. Expected: success, no warnings from our files.
- [ ] **Step 5: Commit** `Firmware: P1 spot sensors and LEDs, barrier interlocks, free exit, fault reporting`

### Task 6: Bench and end-to-end check

**Files:** none (verification); the user's `config.h` is edited to match what is fitted.

- [ ] **Step 1: Flash** COM5 (the user closes the Serial Monitor first). Read serial through `System.IO.Ports.SerialPort` as before. Expected: WiFi connects, polls silent.
- [ ] **Step 2: Spot check with a jumper.** With `SPOTS_FITTED = {"P1-01"}` and LEDs on D23/D22, the user touches D32 to GND for 1 s. Expected: red LED on, and within ~5 s `/api/parking` (checked with `curl`) shows P1-01 `occupied: true, sensor: "live"`; releasing turns it green and free.
- [ ] **Step 3: Barrier check.** Granted P1 scan on the hosted app lifts the P1 servo as before. With `INTERLOCKS_FITTED` for P1 and a jumper on D26 to GND during the hold, the arm stays up; after 60 s blocked, `/api/parking` shows `barrier_fault: true`; releasing clears it and the arm lowers after 1 s clear + hold. With `EXITS_FITTED` for P1, D15 to GND lifts the arm with no scan.
- [ ] **Step 4: Record** what was verified and what was not (sensors not yet owned) in the firmware README status line.
- [ ] **Step 5: Commit** `Firmware README: access-node bench results`

### Task 7: Schematic, README and BOM

**Files:**

- Create: `hardware/access-node/access-node.kicad_sch`, `hardware/access-node/access-node.pdf` (generator script kept in the scratchpad, adapted from `gen_p1_sch.py`)
- Delete: `hardware/p1-node/`
- Modify: `firmware/compound-node/README.md` (wiring table, sensor tuning, partial-hardware behaviour), `docs/hardware-bom.md` (TCRT5000 x 8, 8 LEDs and resistors; drop the P2 servo and the parking HC-SR04s)

- [ ] **Step 1: Generate the schematic** with U1 (DevKit), M1/M2 servos (gate, P1), J1 5 V servo supply, 2 interlock + 2 exit + 4 spot TCRT5000 modules (3 pins: VCC 3.3 V, GND, DO), 8 LEDs each through a resistor (220 Ω red, 220 Ω green with a note about 100-150 Ω for true green), all on net labels; unused DevKit pins get no-connect flags.
- [ ] **Step 2: Verify** with `D:/KICAD/bin/kicad-cli.exe sch erc` (expected: 0 errors; only the embedded-library warnings) and export the PDF.
- [ ] **Step 3: Update README and BOM.**
- [ ] **Step 4: Commit** `Access-node schematic, README wiring and BOM`
