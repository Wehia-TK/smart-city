"""Command channel between the server and the ESP32 nodes.

The gate code calls send_command(); a node collects its commands with take_commands() (that
call doubles as its heartbeat). Backends behind one interface:

  - MemoryTransport:   in-process, for the laptop demo.
  - RedisTransport:    own Redis keys, for the hosted (serverless) app. These keys are separate
                       from the big DB blob on purpose: the blob is reloaded at most every few
                       seconds and rewritten whole, which would delay and clobber commands.
  - PostgresTransport: own tables, for Azure.
  - IotHubTransport:   Azure IoT Hub direct methods and Event Grid reports, on top of one of the
                       above (iothub.py).
"""

import json
import os
import threading
import time
import uuid

from seed import DEVICES

COMMAND_TTL_S = 10  # a command nobody collected in this long is dropped, never run late
ONLINE_WINDOW_S = 5  # a node that polled this recently counts as online
NODE_STATE_WINDOW_S = 15  # spot states and faults stay valid this long: one slow poll must not drop P1 to the fallback
DEFAULT_DEVICE = "gate-node-01"
DEMO_DEVICE_KEY = "demo-device-key"


def _new_command(device, target, action, hold_s, ts):
    return {
        "id": uuid.uuid4().hex[:8],
        "device": device,
        "target": target,
        "action": action,
        "hold_s": hold_s,
        "ts": ts,
    }


def _report(ts, spots, faults, online=None):
    """online: None for a polling node (its poll times decide), True/False from IoT Hub events."""
    rep = {"ts": ts, "spots": dict(spots or {}), "faults": list(faults or [])}
    if online is not None:
        rep["online"] = bool(online)
    return rep


class MemoryTransport:
    def __init__(self, clock=time.time):
        self.clock = clock
        self._lock = threading.Lock()
        self._queues, self._seen, self._acks = {}, {}, {}

    def send_command(self, device, target, action, hold_s=5):
        cmd = _new_command(device, target, action, hold_s, self.clock())
        with self._lock:
            self._queues.setdefault(device, []).append(cmd)
        return cmd

    def take_commands(self, device, spots=None, faults=None):
        with self._lock:
            taken, self._queues[device] = self._queues.get(device, []), []
        self.touch(device, spots, faults)
        return [c for c in taken if self.clock() - c["ts"] <= COMMAND_TTL_S]

    def touch(self, device, spots=None, faults=None, online=None):
        """Heartbeat. Carries the node's latest report (spot states and barrier faults)."""
        with self._lock:
            self._seen[device] = _report(self.clock(), spots, faults, online)

    def report(self, device):
        rep = self._seen.get(device)
        return dict(rep) if rep else {}

    def last_seen(self, device):
        return self.report(device).get("ts")

    def ack(self, device, command_id, ok):
        with self._lock:
            self._acks[command_id] = bool(ok)

    def ack_status(self, command_id):
        return self._acks.get(command_id)


class RedisTransport:
    """redis_call(*command) performs one Redis command and returns its result (see app.redis)."""

    def __init__(self, redis_call, clock=time.time):
        self.redis, self.clock = redis_call, clock

    def send_command(self, device, target, action, hold_s=5):
        cmd = _new_command(device, target, action, hold_s, self.clock())
        key = f"sc:cmd:{device}"
        self.redis("RPUSH", key, json.dumps(cmd, separators=(",", ":")))
        self.redis("EXPIRE", key, 30)
        return cmd

    def take_commands(self, device, spots=None, faults=None):
        raw = self.redis("LPOP", f"sc:cmd:{device}", 20) or []
        self.touch(device, spots, faults)  # one SET: heartbeat and report together
        cmds = [json.loads(r) for r in raw]
        return [c for c in cmds if self.clock() - c["ts"] <= COMMAND_TTL_S]

    def touch(self, device, spots=None, faults=None, online=None):
        value = json.dumps(_report(self.clock(), spots, faults, online), separators=(",", ":"))
        self.redis("SET", f"sc:seen:{device}", value, "EX", 30)

    def report(self, device):
        raw = self.redis("GET", f"sc:seen:{device}")
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except ValueError:
            return {}
        if isinstance(data, (int, float)):  # heartbeat written before reports existed
            return _report(float(data), None, None)
        return _report(float(data.get("ts", 0)), data.get("spots"), data.get("faults"), data.get("online"))

    def last_seen(self, device):
        return self.report(device).get("ts")

    def ack(self, device, command_id, ok):
        self.redis("SET", f"sc:ack:{command_id}", "1" if ok else "0", "EX", 60)

    def ack_status(self, command_id):
        raw = self.redis("GET", f"sc:ack:{command_id}")
        return None if raw is None else raw == "1"


class PostgresTransport:
    """Commands, reports and acks in their own tables (see store.SCHEMA_SQL), outside the main
    document for the same reason as the Redis keys. connect() returns a pooled connection
    context manager that commits on exit."""

    def __init__(self, connect, clock=time.time):
        from psycopg.types.json import Jsonb

        self.connect, self.clock, self._jsonb = connect, clock, Jsonb

    def send_command(self, device, target, action, hold_s=5):
        cmd = _new_command(device, target, action, hold_s, self.clock())
        with self.connect() as conn:
            conn.execute("DELETE FROM device_command WHERE ts < %s", (self.clock() - 30,))
            conn.execute(
                "INSERT INTO device_command (id, device, payload, ts) VALUES (%s, %s, %s, %s)",
                (cmd["id"], device, self._jsonb(cmd), cmd["ts"]),
            )
        return cmd

    def take_commands(self, device, spots=None, faults=None):
        with self.connect() as conn:
            rows = conn.execute(
                "DELETE FROM device_command WHERE device = %s RETURNING payload, ts", (device,)
            ).fetchall()
        self.touch(device, spots, faults)
        cmds = [_as_dict(payload) for payload, _ in sorted(rows, key=lambda r: r[1])]
        return [c for c in cmds if self.clock() - c["ts"] <= COMMAND_TTL_S]

    def touch(self, device, spots=None, faults=None, online=None):
        rep = _report(self.clock(), spots, faults, online)
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO device_report (device, report, ts) VALUES (%s, %s, %s) "
                "ON CONFLICT (device) DO UPDATE SET report = EXCLUDED.report, ts = EXCLUDED.ts",
                (device, self._jsonb(rep), rep["ts"]),
            )

    def report(self, device):
        with self.connect() as conn:
            row = conn.execute("SELECT report FROM device_report WHERE device = %s", (device,)).fetchone()
        if not row:
            return {}
        data = _as_dict(row[0])
        return _report(float(data.get("ts", 0)), data.get("spots"), data.get("faults"), data.get("online"))

    def last_seen(self, device):
        return self.report(device).get("ts")

    def ack(self, device, command_id, ok):
        with self.connect() as conn:
            conn.execute("DELETE FROM device_ack WHERE ts < %s", (self.clock() - 60,))
            conn.execute(
                "INSERT INTO device_ack (command_id, ok, ts) VALUES (%s, %s, %s) "
                "ON CONFLICT (command_id) DO UPDATE SET ok = EXCLUDED.ok, ts = EXCLUDED.ts",
                (command_id, bool(ok), self.clock()),
            )

    def ack_status(self, command_id):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT ok FROM device_ack WHERE command_id = %s AND ts >= %s", (command_id, self.clock() - 60)
            ).fetchone()
        return None if row is None else bool(row[0])


def _as_dict(value):
    """JSON columns come back decoded from psycopg; text from anything else."""
    return value if isinstance(value, dict) else json.loads(value)


def make_transport(redis_call=None, pg_connect=None, env=None):
    """Storage from the configured store; IoT Hub on top when SC_IOTHUB_CONNECTION_STRING is set
    (its service policy connection string; SC_IOTHUB_DEVICE_PREFIX is the environment's prefix)."""
    if pg_connect:
        storage = PostgresTransport(pg_connect)
    else:
        storage = RedisTransport(redis_call) if redis_call else MemoryTransport()
    env = env if env is not None else os.environ
    connection_string = (env.get("SC_IOTHUB_CONNECTION_STRING") or "").strip()
    if not connection_string:
        return storage
    import iothub

    return iothub.IotHubTransport(
        iothub.IotHubServiceClient(connection_string), storage, prefix=env.get("SC_IOTHUB_DEVICE_PREFIX", "").strip()
    )


def is_online(transport, device, clock=time.time):
    seen = transport.last_seen(device)
    return seen is not None and clock() - seen <= ONLINE_WINDOW_S


def _parse_keys(configured):
    """SC_DEVICE_KEYS="id=key,id2=key2" -> {"id": "key", ...}. Tolerates what a pasted env value
    often carries: spaces, a trailing line break, or quotes around the whole value."""
    configured = configured.strip().strip("\"'").strip()
    pairs = {}
    for part in configured.split(","):
        if "=" in part:
            device, key = part.split("=", 1)
            device, key = device.strip().strip("\"'"), key.strip().strip("\"'")
            if device and key:
                pairs[device] = key
    return pairs


def configured_devices(env=os.environ):
    """Device ids that have a key set (ids only, never the keys)."""
    return list(_parse_keys(env.get("SC_DEVICE_KEYS", "")))


def device_key(device_id, env=os.environ):
    """Shared secret for a node, from SC_DEVICE_KEYS. The demo key applies only to a local
    development server (not on Vercel, not in staging or production) and only when no keys are
    configured at all."""
    pairs = _parse_keys(env.get("SC_DEVICE_KEYS", ""))
    if device_id in pairs:
        return pairs[device_id]
    local_dev = "VERCEL" not in env and (env.get("SC_ENV") or "development").lower() == "development"
    if not pairs and local_dev and device_id == DEFAULT_DEVICE:
        return DEMO_DEVICE_KEY
    return None


def device_for_target(target):
    return next((d for d, cfg in DEVICES.items() if target in cfg["modules"]), None)


def parse_node_report(device, spots_q, faults_q):
    """The node's poll carries spots=P1-01:1,P1-02:0 (1 = car) and faults=barrier-P1. Keep only the
    spots and barrier targets configured for that device; ignore anything malformed."""
    cfg = DEVICES.get(device)
    if not cfg:
        return {}, []
    allowed_spots, allowed_targets = set(cfg.get("spots", [])), set(cfg.get("modules", []))
    spots = {}
    for part in (spots_q or "").split(","):
        sid, sep, val = part.partition(":")
        sid, val = sid.strip(), val.strip()
        if sep and sid in allowed_spots and val in ("0", "1"):
            spots[sid] = val == "1"
    faults = []
    for target in (faults_q or "").split(","):
        target = target.strip()
        if target in allowed_targets and target not in faults:
            faults.append(target)
    return spots, faults


def node_state(transport, device, clock=time.time):
    """The node's last report while it is online, otherwise nothing (never stale data)."""
    rep = transport.report(device)
    if not rep or clock() - rep["ts"] > NODE_STATE_WINDOW_S:
        return {"spots": {}, "faults": []}
    return {"spots": rep["spots"], "faults": rep["faults"]}
