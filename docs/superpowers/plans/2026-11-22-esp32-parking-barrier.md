# ESP32 Parking Barrier Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A granted QR scan at the main gate or lot P1/P2 makes the matching real servo barrier on one ESP32 lift, hold, and lower.

**Architecture:** The Flask server gets a small device-transport layer (own Redis keys in the cloud, in-memory locally). A granted parking scan calls `send_command`. One ESP32 polls `GET /api/device/<id>/poll` over HTTP(S), runs each command on the module named in `target`, and acks. Firmware is organised as a node loop plus per-module headers so lights and sensors can join later.

**Tech Stack:** Python 3 / Flask / pytest (server); Arduino IDE, ESP32 core, `ESP32Servo`, `ArduinoJson` v7, `WiFiClientSecure` (firmware); Upstash Redis REST (cloud store).

**Spec:** `docs/superpowers/specs/2026-11-22-esp32-parking-barrier-design.md`

## Global Constraints

- Commands expire after **10 s** (`COMMAND_TTL_S`). A device counts as online if it polled in the last **5 s** (`ONLINE_WINDOW_S`).
- Scan response gains `barrier: "queued" | "offline"`. A dead, unmapped or erroring device never fails or slows a scan.
- Device registry: `gate-node-01` hosts `barrier-gate`, `barrier-P1` and `barrier-P2`. Scan `location` `gate` (the default when none is given) maps to `barrier-gate`; `P1`/`P2` map to their lot barrier; `clubhouse` maps to nothing.
- The gate IR beam, guard button and LCD are out of scope: the gate barrier closes on its timer only.
- Auth: header `X-Device-Key`, key per device from env `SC_DEVICE_KEYS` (`id=key,id2=key2`); local default `gate-node-01=demo-device-key` only when not on Vercel.
- Commands and heartbeats must **not** go in the `DB` blob; poll/ack routes must not trigger the blob reload in `refresh_shared_state`.
- Barrier hold default **5 s**; the node clamps any `hold_s` to **1-15 s**. Barriers start closed and stay closed if WiFi or the server is down.
- Barrier timing uses `millis()`, never `delay()`, in the main loop path. `config.h` is git-ignored; `config.example.h` is committed.
- Servos run from a separate 5 V supply with grounds joined. Analog sensors added later use ADC1 pins only.

## Review Focus

- Scan at P1 while the ESP32 is offline, ESP32 polls 11 s later: it gets nothing (no late lift).
- A reservation for P1 scanned at P2, an invalid QR, an expired QR, a revoked or used pass at the main gate, or any clubhouse scan: no command is queued.
- Poll or ack with a missing or wrong key returns 401 and consumes no commands.
- Two polls at once never deliver the same command twice.
- Redis error or an unmapped lot while queuing: the scan still returns granted with `barrier: "offline"`.

## File Structure

- Create `backend/demo_server/devices.py`: transport interface, `MemoryTransport`, `RedisTransport`, key lookup, online check.
- Modify `backend/demo_server/seed.py`: `DEVICES` registry constant.
- Modify `backend/demo_server/app.py`: transport instance, poll/ack routes, reload bypass, `gate_scan` hook.
- Create `backend/demo_server/tests/conftest.py`, `test_devices.py`, `test_device_api.py`, `test_gate_barrier.py`.
- Create `requirements-dev.txt` (pytest).
- Create `firmware/compound-node/` : `compound-node.ino`, `barrier.h`, `config.example.h`, `README.md`.
- Modify `.gitignore`, `docs/hardware-bom.md`, `docs/demo-guide.md`.

---

### Task 1: Device transport layer

**Files:**

- Create: `backend/demo_server/devices.py`, `backend/demo_server/tests/conftest.py`, `backend/demo_server/tests/test_devices.py`, `requirements-dev.txt`
- Modify: `backend/demo_server/seed.py` (add after `LOT_SIZES`)

**Interfaces:**

- Produces (`devices.py`):
  - constants `COMMAND_TTL_S = 10`, `ONLINE_WINDOW_S = 5`
  - `class MemoryTransport(clock=time.time)` and `class RedisTransport(redis_call, clock=time.time)`, both with:
    - `send_command(device: str, target: str, action: str, hold_s: int = 5) -> dict` returning `{"id", "device", "target", "action", "hold_s", "ts"}`
    - `take_commands(device: str) -> list[dict]` (removes them, drops expired, records `last_seen`)
    - `touch(device: str) -> None`, `last_seen(device: str) -> float | None`
    - `ack(device: str, command_id: str, ok: bool) -> None`, `ack_status(command_id: str) -> bool | None`
  - `make_transport(redis_call=None)` returns `RedisTransport` if `redis_call` else `MemoryTransport`
  - `is_online(transport, device: str, clock=time.time) -> bool`
  - `device_key(device_id: str, env=os.environ) -> str | None`
  - `device_for_target(target: str) -> str | None` (looks up `seed.DEVICES`)
- Produces (`seed.py`): `DEVICES = {"gate-node-01": {"modules": ["barrier-gate", "barrier-P1", "barrier-P2"]}}`

- [ ] **Step 1: Add `pytest` to `requirements-dev.txt`; write `conftest.py`** that puts `backend/demo_server` on `sys.path`, sets `SC_DATA` to a temp file and clears `KV_REST_API_*`/`UPSTASH_*` env before anything imports `app`. Run `pip install -r requirements-dev.txt -r requirements.txt`.
- [ ] **Step 2: Write failing tests in `test_devices.py`**, parametrised over `MemoryTransport` and `RedisTransport` (the latter driven by a small in-test fake `redis_call` supporting `RPUSH`, `LPOP key count`, `SET ... EX`, `GET`), using a fake clock:
  - `test_send_then_take_returns_command_once`: send, `take_commands` returns it, second take returns `[]`.
  - `test_take_drops_commands_older_than_ttl`: send, advance clock 11 s, take returns `[]`.
  - `test_take_records_last_seen` and `test_is_online_window`: online at +4 s after a take, offline at +6 s, offline if never seen.
  - `test_commands_are_per_device`.
  - `test_ack_status`: `ack_status(id)` is `None`, then `True` after `ack(..., ok=True)`.
  - `test_device_key_from_env`: `device_key("gate-node-01", {"SC_DEVICE_KEYS": "gate-node-01=k1,x=k2"}) == "k1"`; unknown device is `None`; default `demo-device-key` when env is empty and `VERCEL` is unset; `None` when `VERCEL` is set and env is empty.
  - `test_device_for_target`: `barrier-gate`, `barrier-P1` and `barrier-P2` map to `gate-node-01`; `barrier-P9` and `barrier-clubhouse` are `None`.
- [ ] **Step 3: Run** `pytest backend/demo_server/tests/test_devices.py -v`. Expected: FAIL (module missing).
- [ ] **Step 4: Implement `devices.py` and the `DEVICES` constant.** Redis keys: `sc:cmd:<device>` (list of JSON, `RPUSH` then `EXPIRE` 30), `sc:seen:<device>` (`SET` with `EX 30`), `sc:ack:<id>` (`SET` with `EX 60`). `take_commands` uses `LPOP key 20`, treats `None` as empty, filters by `ts`. Use a `threading.Lock` in `MemoryTransport`.
- [ ] **Step 5: Run the tests.** Expected: PASS.
- [ ] **Step 6: Commit** `feat(devices): command transport with memory and redis backends`

### Task 2: Device poll/ack API

**Files:**

- Modify: `backend/demo_server/app.py` (near `refresh_shared_state` ~line 98, and a new section after the gate routes ~line 397)
- Test: `backend/demo_server/tests/test_device_api.py`

**Interfaces:**

- Consumes: Task 1's `make_transport`, `device_key`, `is_online`.
- Produces in `app.py`: module-level `transport = devices.make_transport(redis if REDIS_URL else None)`; `@require_device` decorator (reads `X-Device-Key`, compares with `hmac.compare_digest`, 401 on missing/wrong/unknown device); routes `GET /api/device/<device>/poll` returning `{"commands": [...]}` and `POST /api/device/<device>/ack` with body `{"command_id": str, "ok": bool}` returning `{"ok": true}`.

- [ ] **Step 1: Write failing tests** with the Flask test client and a fresh `MemoryTransport` swapped into `app.transport` per test:
  - `test_poll_requires_key`: no header and wrong header both give 401, and a queued command is still there afterwards (Review Focus).
  - `test_poll_returns_and_consumes_commands`: queue one, poll returns it, second poll returns `{"commands": []}`.
  - `test_poll_marks_device_online`.
  - `test_ack_records_status`, and `test_ack_requires_key`.
  - `test_poll_does_not_reload_db`: monkeypatch `app.load` to raise, set `app.REDIS_URL` truthy, poll succeeds (proves the reload bypass).
- [ ] **Step 2: Run** `pytest backend/demo_server/tests/test_device_api.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** In `refresh_shared_state`, return early when `request.path.startswith("/api/device/")`. Poll calls `transport.take_commands(device)`.
- [ ] **Step 4: Run the tests.** Expected: PASS. Also run `pytest backend/demo_server/tests -v`.
- [ ] **Step 5: Commit** `feat(api): device poll and ack endpoints`

### Task 3: Queue an open command on a granted gate or lot scan

**Files:**

- Modify: `backend/demo_server/app.py` (`gate_scan`, ~line 383)
- Test: `backend/demo_server/tests/test_gate_barrier.py`

**Interfaces:**

- Consumes: Task 1's `device_for_target`, `is_online`; Task 2's `app.transport`.
- Produces: `queue_barrier_open(location: str) -> str` (returns `"queued"` or `"offline"`). A scan response with `decision == "granted"` at location `gate`, `P1` or `P2` carries `barrier`. The stored gate-log event is not modified (return a copy). Denied and clubhouse results get no `barrier` key.

- [ ] **Step 1: Write failing tests.** A helper logs in through `/api/login` as `omar@demo.sc` (password `DEMO_PASSWORD` from `seed`) and as the seeded user with role `security`, creates a reservation (`POST /api/parking/reservations {"lot": "P1", "hours": 2, "start_in_hours": 0}`), fetches its QR token, and scans. Cases:
  - `test_granted_p1_scan_queues_barrier_p1_open`: device recently polled, so `barrier == "queued"`, and `take_commands("gate-node-01")` returns one command with `target == "barrier-P1"`, `action == "open"`, `hold_s == 5`.
  - `test_granted_p2_scan_targets_p2`.
  - `test_offline_device_still_grants`: never polled, so `granted` with `barrier == "offline"`.
  - `test_stale_command_not_delivered`: scan while offline, advance the transport clock 11 s, take returns `[]`.
  - `test_wrong_lot_scan_queues_nothing`: P1 reservation scanned at P2 is denied and `take_commands` is `[]`.
  - `test_invalid_qr_queues_nothing`.
  - `test_main_gate_member_scan_queues_barrier_gate`: Omar's personal QR (`GET` the member QR endpoint, see `/api/passes/.../qr` and the member QR route in `app.py`) scanned with `location: "gate"` and again with no `location` is granted and queues `barrier-gate` with `action == "open"`.
  - `test_main_gate_visitor_pass_queues_barrier_gate`.
  - `test_main_gate_revoked_pass_queues_nothing`.
  - `test_clubhouse_scan_queues_nothing`.
  - `test_transport_error_does_not_break_scan`: replace `app.transport.send_command` with one that raises, scan is still `granted` with `barrier == "offline"`.
- [ ] **Step 2: Run** `pytest backend/demo_server/tests/test_gate_barrier.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement the hook** in `gate_scan` after the decision is made (`location = body.get("location") or "gate"`): look up `device_for_target(f"barrier-{location}")`; enqueue only when `decision == "granted"`; wrap enqueue in `try/except Exception`; derive `barrier` from `is_online`; an unmapped location (clubhouse) gets no `barrier` key and no command. Keep it in the helper `queue_barrier_open(location) -> str`.
- [ ] **Step 4: Run all server tests.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(gate): open the lot barrier on a granted scan`

### Task 4: Barrier firmware module

**Files:**

- Create: `firmware/compound-node/barrier.h`

**Interfaces:**

- Produces: `class Barrier` with `void begin(uint8_t pin, const char* target)`, `bool handles(const char* target) const`, `void open(uint32_t holdMs)`, `void update()`, `bool isOpen() const`. Defaults: closed angle 0, open angle 90 (constants at the top of the file). `open()` clamps `holdMs` to 1000-15000 and, if already open, restarts the hold instead of stacking. `update()` closes when `(int32_t)(millis() - closeAt) >= 0` (rollover-safe). No `delay()`.

- [ ] **Step 1: Implement `barrier.h`** using `ESP32Servo` (`attach` with 500-2400 µs). `begin` writes the closed angle.
- [ ] **Step 2: Bench check** with a throwaway sketch (not committed): call `open(3000)` from `setup()`, `update()` in `loop()`. Expected: servo lifts, lowers after about 3 s; a second `open(3000)` at 2 s keeps it up until 3 s after the second call.
- [ ] **Step 3: Commit** `feat(firmware): non-blocking barrier module`

### Task 5: Node sketch, config and end-to-end check

**Files:**

- Create: `firmware/compound-node/compound-node.ino`, `firmware/compound-node/config.example.h`, `firmware/compound-node/README.md`
- Modify: `.gitignore` (add `firmware/**/config.h`), `docs/hardware-bom.md` (merge §1 gate and §2 parking into one node `gate-node-01`: one ESP32 (-260), the MG996R gate servo plus one SG90 per lot, a 5 V supply of at least 3 A; keep the IR beam, button and LCD listed as the next modules), `docs/demo-guide.md` (short "Real barrier" step)

**Interfaces:**

- Consumes: Task 4's `Barrier`; the Task 2 HTTP API (`GET .../poll` JSON `{"commands":[{id,target,action,hold_s}]}`, `POST .../ack` `{command_id, ok}`).
- Produces: `config.example.h` defines `WIFI_SSID`, `WIFI_PASSWORD`, `SERVER_URL`, `DEVICE_ID` (`"gate-node-01"`), `DEVICE_KEY`, `POLL_INTERVAL_MS` (1000), `HTTP_TIMEOUT_MS` (2000), `ALLOW_INSECURE_TLS` (0), `ROOT_CA` (PEM string, empty by default), `PIN_BARRIER_GATE` (21), `PIN_BARRIER_P1` (18), `PIN_BARRIER_P2` (19).

- [ ] **Step 1: Write `compound-node.ino`.** Three `Barrier` instances (`barrier-gate`, `barrier-P1`, `barrier-P2`). `loop()` calls `update()` on every barrier first, then, if `POLL_INTERVAL_MS` has passed, polls. Polling uses `HTTPClient` with `X-Device-Key`; the client is `WiFiClientSecure` for `https://` URLs (pinned `ROOT_CA`, or `setInsecure()` only when `ALLOW_INSECURE_TLS`). For each command, dispatch by `target` to the barrier whose `handles()` matches, then ack `ok:true`; an unknown target or action is acked `ok:false` and ignored. If WiFi is down, call `WiFi.reconnect()` at most every 5 s and skip polling. Log every poll result, open and ack to `Serial` at 115200.
- [ ] **Step 2: Write `config.example.h`, the README** (board: ESP32 Dev Module; libraries and versions used; wiring: servos on `PIN_BARRIER_P1`/`P2`, separate 5 V supply, common ground; copy `config.example.h` to `config.h`), and the `.gitignore`, BOM and demo-guide edits.
- [ ] **Step 3: Verify locally.** Start the server (`start-demo.bat`), flash the ESP32 with an `http://<laptop-ip>:5000` config. Reserve a spot in P1 in the app, scan its QR at the lot gate (security view). Expected: Serial shows the poll returning an `open` for `barrier-P1`, the P1 servo lifts and lowers, an ack is logged, and the scan response said `barrier: "queued"`. Repeat for P2, then scan a resident QR at the main gate (scanner location "gate"): only the gate servo moves. Scan an invalid QR: nothing moves.
- [ ] **Step 4: Verify failure behaviour.** Unplug the ESP32 and scan: response says `offline` and the scan still completes. Turn WiFi off and on at the router: servos stay closed and polling resumes.
- [ ] **Step 5: Verify in the cloud.** Point `SERVER_URL` at the hosted app (HTTPS), set `SC_DEVICE_KEYS` there, and repeat Step 3. Count requests for a few minutes and note the interval and daily cost in the README.
- [ ] **Step 6: Commit** `feat(firmware): ESP32 node that opens the lot barriers`
