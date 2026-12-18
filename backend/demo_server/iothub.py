"""Azure IoT Hub as the channel between the API and the ESP32 nodes (ADR 0007).

- Commands go to a node as a **direct method** ("barrier"); the node's reply comes back in the
  same call, so the acknowledgement is immediate.
- Reports (spot states, barrier faults) and connect/disconnect events reach the API through an
  **Event Grid** subscription on the hub, posted to /api/iot/events.
- A node that is not connected to the hub (HTTP-polling firmware, or a hub hiccup) still gets its
  commands: they fall back to the queue that GET /api/device/<id>/poll serves.

One hub is shared by staging and production; device ids carry the environment as a prefix
(``staging-gate-node-01``). This module only ever talks to devices with its own prefix.

The service client uses the hub's REST API with a SAS token from the service connection string,
so no Azure SDK is needed.
"""

import base64
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request

import devices

API_VERSION = "2021-04-12"
METHOD_NAME = "barrier"
METHOD_TIMEOUT_S = 5  # connect and response timeouts for one direct method call
IOT_ONLINE_WINDOW_S = 150  # a hub-connected node reports at least every 60 s; allow two misses

EVENT_TELEMETRY = "Microsoft.Devices.DeviceTelemetry"
EVENT_CONNECTED = "Microsoft.Devices.DeviceConnected"
EVENT_DISCONNECTED = "Microsoft.Devices.DeviceDisconnected"
EVENT_VALIDATION = "Microsoft.EventGrid.SubscriptionValidationEvent"


class HubError(Exception):
    pass


def parse_connection_string(value):
    """HostName=...;SharedAccessKeyName=...;SharedAccessKey=... -> dict."""
    parts = dict(p.split("=", 1) for p in value.strip().split(";") if "=" in p)
    missing = {"HostName", "SharedAccessKeyName", "SharedAccessKey"} - parts.keys()
    if missing:
        raise ValueError(f"IoT Hub connection string is missing {', '.join(sorted(missing))}")
    return parts


def sas_token(resource_uri, key_b64, policy_name=None, expiry=None, ttl_s=3600):
    """Shared access signature for an IoT Hub resource (the same scheme devices use)."""
    expiry = int(expiry if expiry is not None else time.time() + ttl_s)
    encoded_uri = urllib.parse.quote(resource_uri, safe="")
    to_sign = f"{encoded_uri}\n{expiry}".encode()
    signature = base64.b64encode(hmac.new(base64.b64decode(key_b64), to_sign, hashlib.sha256).digest())
    token = f"SharedAccessSignature sr={encoded_uri}&sig={urllib.parse.quote(signature, safe='')}&se={expiry}"
    return token + (f"&skn={policy_name}" if policy_name else "")


class IotHubServiceClient:
    """Calls direct methods through the hub's REST API."""

    def __init__(self, connection_string, opener=urllib.request.urlopen):
        cfg = parse_connection_string(connection_string)
        self.host, self.policy, self.key = cfg["HostName"], cfg["SharedAccessKeyName"], cfg["SharedAccessKey"]
        self.opener = opener

    def invoke(self, device_id, method, payload):
        """Returns (status, payload): the node's own status (200 = done) and reply, or the hub's
        HTTP status (404 = device not connected) with its error body."""
        url = f"https://{self.host}/twins/{urllib.parse.quote(device_id, safe='')}/methods?api-version={API_VERSION}"
        body = {
            "methodName": method,
            "payload": payload,
            "connectTimeoutInSeconds": METHOD_TIMEOUT_S,
            "responseTimeoutInSeconds": METHOD_TIMEOUT_S,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            method="POST",
            headers={
                "Authorization": sas_token(self.host, self.key, self.policy),
                "Content-Type": "application/json",
            },
        )
        try:
            with self.opener(req, timeout=2 * METHOD_TIMEOUT_S + 2) as res:
                data = json.loads(res.read() or b"{}")
            return int(data.get("status", 200)), data.get("payload")
        except urllib.error.HTTPError as exc:
            try:
                detail = json.loads(exc.read() or b"{}")
            except ValueError:
                detail = {}
            return exc.code, detail
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise HubError(str(exc)) from exc


class IotHubTransport:
    """Same interface as the transports in devices.py. ``storage`` (Postgres in Azure, memory in
    tests) keeps reports, acks and the HTTP fallback queue."""

    def __init__(self, hub, storage, prefix="", clock=time.time):
        self.hub, self.storage, self.prefix, self.clock = hub, storage, prefix, clock

    # ---- device ids on the shared hub

    def hub_id(self, device):
        return f"{self.prefix}-{device}" if self.prefix else device

    def local_id(self, hub_device_id):
        """The node id this environment uses, or None for another environment's device."""
        if not self.prefix:
            return hub_device_id
        head = f"{self.prefix}-"
        return hub_device_id[len(head) :] if hub_device_id.startswith(head) else None

    # ---- commands

    def send_command(self, device, target, action, hold_s=5):
        cmd = devices._new_command(device, target, action, hold_s, self.clock())
        try:
            status, reply = self.hub.invoke(self.hub_id(device), METHOD_NAME, cmd)
        except HubError:
            status, reply = None, None
        if status is not None and 200 <= status < 300:
            ok = bool(reply.get("ok", True)) if isinstance(reply, dict) else True
            self.storage.ack(device, cmd["id"], ok)
            return {**cmd, "delivered": True}
        if status is not None and status < 400:  # the node answered with its own error status
            self.storage.ack(device, cmd["id"], False)
            return {**cmd, "delivered": True}
        # Not connected to the hub: an HTTP-polling node can still collect it.
        return {**self.storage.send_command(device, target, action, hold_s), "delivered": False}

    def take_commands(self, device, spots=None, faults=None):
        return self.storage.take_commands(device, spots=spots, faults=faults)

    # ---- reports and presence

    def touch(self, device, spots=None, faults=None, online=None):
        self.storage.touch(device, spots, faults, online=online)

    def report(self, device):
        rep = self.storage.report(device)
        online = rep.get("online")
        if online is None:  # last heard over HTTP polling: its own timestamps decide
            return rep
        if online and self.clock() - rep["ts"] <= IOT_ONLINE_WINDOW_S:
            return {**rep, "ts": self.clock()}  # connected to the hub: as fresh as a poll
        return {}

    def last_seen(self, device):
        return self.report(device).get("ts")

    def ack(self, device, command_id, ok):
        self.storage.ack(device, command_id, ok)

    def ack_status(self, command_id):
        return self.storage.ack_status(command_id)

    # ---- Event Grid

    def handle_event(self, event):
        """Apply one Event Grid event from the hub. Returns the node id it concerned, or None."""
        kind = event.get("eventType")
        data = event.get("data") or {}
        hub_device = _event_device_id(event)
        device = self.local_id(hub_device) if hub_device else None
        if not device or device not in devices.DEVICES:
            return None
        previous = self.storage.report(device)
        if kind == EVENT_TELEMETRY:
            body = _telemetry_body(data)
            spots, faults = devices.parse_node_report(device, body.get("spots"), body.get("faults"))
            self.touch(device, spots, faults, online=True)
        elif kind == EVENT_CONNECTED:
            self.touch(device, previous.get("spots"), previous.get("faults"), online=True)
        elif kind == EVENT_DISCONNECTED:
            self.touch(device, previous.get("spots"), previous.get("faults"), online=False)
        else:
            return None
        return device


def _event_device_id(event):
    subject = event.get("subject") or ""
    if subject.startswith("devices/"):
        return subject.split("/", 2)[1]
    data = event.get("data") or {}
    system = data.get("systemProperties") or {}
    return data.get("deviceId") or system.get("iothub-connection-device-id")


def _telemetry_body(data):
    """The node sends {"spots": "P1-01:1,P1-02:0", "faults": "barrier-P1"} as UTF-8 JSON. Event
    Grid passes it through as an object, or base64 when the content type was not set."""
    body = data.get("body")
    if isinstance(body, str):
        try:
            body = json.loads(base64.b64decode(body, validate=True))
        except ValueError:
            try:
                body = json.loads(body)
            except ValueError:
                return {}
    return body if isinstance(body, dict) else {}


def validation_response(events):
    """Event Grid's subscription handshake: echo the validation code, or None."""
    for event in events:
        if event.get("eventType") == EVENT_VALIDATION:
            return {"validationResponse": (event.get("data") or {}).get("validationCode")}
    return None
