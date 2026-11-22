"""Command channel between the server and the ESP32 nodes.

The gate code calls send_command(); a node collects its commands with take_commands() (that
call doubles as its heartbeat). Two backends behind one interface:

  - MemoryTransport: in-process, for the laptop demo.
  - RedisTransport:  own Redis keys, for the hosted (serverless) app. These keys are separate
                     from the big DB blob on purpose: the blob is reloaded at most every few
                     seconds and rewritten whole, which would delay and clobber commands.
"""
import json
import os
import threading
import time
import uuid

from seed import DEVICES

COMMAND_TTL_S = 10       # a command nobody collected in this long is dropped, never run late
ONLINE_WINDOW_S = 5      # a node that polled this recently counts as online
DEFAULT_DEVICE = "gate-node-01"
DEMO_DEVICE_KEY = "demo-device-key"


def _new_command(device, target, action, hold_s, ts):
    return {"id": uuid.uuid4().hex[:8], "device": device, "target": target, "action": action,
            "hold_s": hold_s, "ts": ts}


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

    def take_commands(self, device):
        with self._lock:
            taken, self._queues[device] = self._queues.get(device, []), []
        self.touch(device)
        return [c for c in taken if self.clock() - c["ts"] <= COMMAND_TTL_S]

    def touch(self, device):
        with self._lock:
            self._seen[device] = self.clock()

    def last_seen(self, device):
        return self._seen.get(device)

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

    def take_commands(self, device):
        raw = self.redis("LPOP", f"sc:cmd:{device}", 20) or []
        self.touch(device)
        cmds = [json.loads(r) for r in raw]
        return [c for c in cmds if self.clock() - c["ts"] <= COMMAND_TTL_S]

    def touch(self, device):
        self.redis("SET", f"sc:seen:{device}", repr(self.clock()), "EX", 30)

    def last_seen(self, device):
        raw = self.redis("GET", f"sc:seen:{device}")
        return float(raw) if raw else None

    def ack(self, device, command_id, ok):
        self.redis("SET", f"sc:ack:{command_id}", "1" if ok else "0", "EX", 60)

    def ack_status(self, command_id):
        raw = self.redis("GET", f"sc:ack:{command_id}")
        return None if raw is None else raw == "1"


def make_transport(redis_call=None):
    return RedisTransport(redis_call) if redis_call else MemoryTransport()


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
    """Shared secret for a node, from SC_DEVICE_KEYS. The demo key applies only off Vercel and
    only when no keys are configured at all."""
    pairs = _parse_keys(env.get("SC_DEVICE_KEYS", ""))
    if device_id in pairs:
        return pairs[device_id]
    if not pairs and "VERCEL" not in env and device_id == DEFAULT_DEVICE:
        return DEMO_DEVICE_KEY
    return None


def device_for_target(target):
    return next((d for d, cfg in DEVICES.items() if target in cfg["modules"]), None)
