"""IoT Hub transport, service client and Event Grid webhook, with a fake hub (no Azure needed)."""

import base64
import hashlib
import hmac
import io
import json
import time
import urllib.error
import urllib.parse

import iothub
import pytest

import app as server
import devices
from seed import DEMO_PASSWORD

DEV = "gate-node-01"
HUB_DEV = f"staging-{DEV}"
KEY = base64.b64encode(b"0123456789abcdef0123456789abcdef").decode()
CONNECTION_STRING = f"HostName=iot-sc-test.azure-devices.net;SharedAccessKeyName=api-service;SharedAccessKey={KEY}"


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


class FakeHub:
    """Answers direct methods like IoT Hub would: (status, payload), or raises HubError."""

    def __init__(self, status=200, reply=None, error=None):
        self.status, self.reply, self.error = status, reply if reply is not None else {"ok": True}, error
        self.calls = []

    def invoke(self, device_id, method, payload):
        self.calls.append((device_id, method, payload))
        if self.error:
            raise self.error
        return self.status, self.reply


@pytest.fixture
def clock():
    return Clock()


def make(hub=None, clock=None, prefix="staging"):
    clock = clock or Clock()
    return iothub.IotHubTransport(hub or FakeHub(), devices.MemoryTransport(clock=clock), prefix=prefix, clock=clock)


def telemetry(device_id=HUB_DEV, body=None, encode=False):
    body = body if body is not None else {"spots": "P1-01:1,P1-02:0", "faults": "barrier-P1"}
    if encode:
        body = base64.b64encode(json.dumps(body).encode()).decode()
    return {
        "eventType": iothub.EVENT_TELEMETRY,
        "subject": f"devices/{device_id}",
        "data": {"systemProperties": {"iothub-connection-device-id": device_id}, "body": body},
    }


def presence(kind, device_id=HUB_DEV):
    return {"eventType": kind, "subject": f"devices/{device_id}", "data": {"deviceId": device_id}}


# --------------------------------------------------------------------------- SAS and connection strings


def test_sas_token_is_signed_over_the_encoded_uri_and_expiry():
    token = iothub.sas_token("hub.azure-devices.net", KEY, "api-service", expiry=1700000000)
    fields = dict(p.split("=", 1) for p in token.removeprefix("SharedAccessSignature ").split("&"))
    assert fields["sr"] == "hub.azure-devices.net" and fields["se"] == "1700000000" and fields["skn"] == "api-service"
    expected = base64.b64encode(
        hmac.new(base64.b64decode(KEY), b"hub.azure-devices.net\n1700000000", hashlib.sha256).digest()
    ).decode()
    assert urllib.parse.unquote(fields["sig"]) == expected


def test_connection_string_must_be_complete():
    assert iothub.parse_connection_string(CONNECTION_STRING)["HostName"] == "iot-sc-test.azure-devices.net"
    with pytest.raises(ValueError, match="SharedAccessKey"):
        iothub.parse_connection_string("HostName=x;SharedAccessKeyName=y")


# --------------------------------------------------------------------------- service client


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_client_invokes_the_direct_method_over_rest():
    seen = {}

    def opener(req, timeout):
        seen.update(url=req.full_url, auth=req.headers["Authorization"], body=json.loads(req.data), timeout=timeout)
        return FakeResponse(json.dumps({"status": 200, "payload": {"ok": True}}).encode())

    client = iothub.IotHubServiceClient(CONNECTION_STRING, opener=opener)
    assert client.invoke(HUB_DEV, "barrier", {"target": "barrier-P1"}) == (200, {"ok": True})
    assert seen["url"].startswith(f"https://iot-sc-test.azure-devices.net/twins/{HUB_DEV}/methods?api-version=")
    assert seen["auth"].startswith("SharedAccessSignature sr=iot-sc-test.azure-devices.net&")
    assert seen["body"]["methodName"] == "barrier" and seen["body"]["payload"] == {"target": "barrier-P1"}


def test_client_returns_the_hub_status_when_the_device_is_offline():
    def opener(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b'{"errorCode": 404103}'))

    client = iothub.IotHubServiceClient(CONNECTION_STRING, opener=opener)
    assert client.invoke(HUB_DEV, "barrier", {}) == (404, {"errorCode": 404103})


def test_client_raises_hub_error_on_network_failure():
    def opener(req, timeout):
        raise urllib.error.URLError("no route")

    with pytest.raises(iothub.HubError):
        iothub.IotHubServiceClient(CONNECTION_STRING, opener=opener).invoke(HUB_DEV, "barrier", {})


# --------------------------------------------------------------------------- transport


def test_command_goes_to_the_prefixed_device_and_is_acked_at_once():
    hub = FakeHub()
    t = make(hub)
    cmd = t.send_command(DEV, "barrier-P1", "open", hold_s=5)
    ((device_id, method, payload),) = hub.calls
    assert (device_id, method) == (HUB_DEV, "barrier")
    assert (payload["target"], payload["action"], payload["hold_s"]) == ("barrier-P1", "open", 5)
    assert cmd["delivered"] is True and t.ack_status(cmd["id"]) is True
    assert t.take_commands(DEV) == []  # nothing left for HTTP polling


def test_node_refusal_is_recorded_as_a_failed_ack():
    t = make(FakeHub(reply={"ok": False}))
    assert t.ack_status(t.send_command(DEV, "barrier-P1", "open")["id"]) is False


@pytest.mark.parametrize("hub", [FakeHub(status=404, reply={}), FakeHub(error=iothub.HubError("down"))])
def test_command_falls_back_to_http_polling_when_the_hub_cannot_deliver(hub):
    t = make(hub)
    cmd = t.send_command(DEV, "barrier-gate", "open")
    assert cmd["delivered"] is False
    (queued,) = t.take_commands(DEV)
    assert queued["target"] == "barrier-gate"


def test_telemetry_reports_spots_and_faults_and_marks_the_node_online(clock):
    t = make(clock=clock)
    assert t.handle_event(telemetry()) == DEV
    assert devices.node_state(t, DEV, clock=clock) == {
        "spots": {"P1-01": True, "P1-02": False},
        "faults": ["barrier-P1"],
    }
    clock.t += 100  # longer than a polling node's window, within two IoT heartbeats
    assert devices.is_online(t, DEV, clock=clock)
    assert devices.node_state(t, DEV, clock=clock)["spots"]["P1-01"] is True


def test_base64_bodies_are_decoded(clock):
    t = make(clock=clock)
    t.handle_event(telemetry(body={"spots": "P1-03:1"}, encode=True))
    assert devices.node_state(t, DEV, clock=clock)["spots"] == {"P1-03": True}


def test_silence_past_two_heartbeats_means_offline(clock):
    t = make(clock=clock)
    t.handle_event(telemetry())
    clock.t += iothub.IOT_ONLINE_WINDOW_S + 1
    assert not devices.is_online(t, DEV, clock=clock)
    assert devices.node_state(t, DEV, clock=clock) == {"spots": {}, "faults": []}


def test_disconnect_and_reconnect_keep_the_last_report(clock):
    t = make(clock=clock)
    t.handle_event(telemetry())
    t.handle_event(presence(iothub.EVENT_DISCONNECTED))
    assert not devices.is_online(t, DEV, clock=clock)
    t.handle_event(presence(iothub.EVENT_CONNECTED))
    assert devices.is_online(t, DEV, clock=clock)
    assert devices.node_state(t, DEV, clock=clock)["faults"] == ["barrier-P1"]


@pytest.mark.parametrize("device_id", [f"prod-{DEV}", "staging-unknown-node", DEV])
def test_other_environments_and_unknown_devices_are_ignored(device_id):
    t = make()
    assert t.handle_event(telemetry(device_id)) is None
    assert t.report(DEV) == {}


def test_http_polling_still_works_on_top(clock):
    t = make(clock=clock)
    t.take_commands(DEV, spots={"P1-04": True})
    assert devices.is_online(t, DEV, clock=clock)
    clock.t += devices.ONLINE_WINDOW_S + 1  # a polling node uses the short window again
    assert not devices.is_online(t, DEV, clock=clock)


def test_untrusted_report_values_are_filtered(clock):
    t = make(clock=clock)
    t.handle_event(telemetry(body={"spots": "P1-01:1,P9-99:1,P1-02:maybe", "faults": "barrier-gate,rm -rf"}))
    assert devices.node_state(t, DEV, clock=clock) == {"spots": {"P1-01": True}, "faults": ["barrier-gate"]}


def test_make_transport_uses_iot_hub_only_when_configured():
    assert isinstance(devices.make_transport(env={}), devices.MemoryTransport)
    t = devices.make_transport(
        env={"SC_IOTHUB_CONNECTION_STRING": CONNECTION_STRING, "SC_IOTHUB_DEVICE_PREFIX": "prod"}
    )
    assert isinstance(t, iothub.IotHubTransport) and t.hub_id(DEV) == f"prod-{DEV}"
    assert isinstance(t.storage, devices.MemoryTransport)


# --------------------------------------------------------------------------- webhook and gate


EVENT_KEY = "event-grid-test-key"


@pytest.fixture
def iot_client(monkeypatch):
    clock = Clock()
    clock.t = time.time()
    hub = FakeHub()
    monkeypatch.setattr(server, "DB", server.seed_data())
    monkeypatch.setattr(server, "transport", make(hub, clock=clock))
    monkeypatch.setenv("SC_EVENTGRID_KEY", EVENT_KEY)
    client = server.app.test_client()
    client.hub = hub
    return client


def post_events(client, events, key=EVENT_KEY):
    return client.post(f"/api/iot/events?key={key}", json=events)


def test_webhook_rejects_a_missing_or_wrong_key(iot_client):
    assert iot_client.post("/api/iot/events", json=[]).status_code == 401
    assert post_events(iot_client, [], key="wrong").status_code == 401


def test_webhook_answers_the_event_grid_handshake(iot_client):
    res = post_events(iot_client, [{"eventType": iothub.EVENT_VALIDATION, "data": {"validationCode": "abc-123"}}])
    assert res.status_code == 200 and res.get_json() == {"validationResponse": "abc-123"}


def test_webhook_is_refused_when_iot_hub_is_not_configured(iot_client, monkeypatch):
    monkeypatch.setattr(server, "transport", devices.MemoryTransport())
    assert post_events(iot_client, [telemetry()]).status_code == 409


def test_telemetry_through_the_webhook_drives_the_p1_spots(iot_client):
    server.NODE_CACHE[DEV] = (time.time(), {"spots": {}, "faults": []})  # a stale cached read
    res = post_events(iot_client, [telemetry(body={"spots": "P1-01:1,P1-02:0"})])
    assert res.get_json() == {"ok": True, "handled": 1}
    token = iot_client.post("/api/login", json={"email": "omar@demo.sc", "password": DEMO_PASSWORD}).get_json()["token"]
    data = iot_client.get("/api/parking", headers={"Authorization": f"Bearer {token}"}).get_json()
    p1_01 = next(s for s in data["spots"] if s["id"] == "P1-01")
    assert (p1_01["occupied"], p1_01["sensor"]) == (True, "live")


def test_manual_gate_open_calls_the_direct_method(iot_client):
    token = iot_client.post("/api/login", json={"email": "gate@demo.sc", "password": DEMO_PASSWORD}).get_json()["token"]
    res = iot_client.post("/api/gate/open", json={"reason": "Ambulance"}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200 and res.get_json()["barrier"] == "queued"  # delivered, though never reported
    ((device_id, method, payload),) = iot_client.hub.calls
    assert (device_id, method, payload["target"]) == (HUB_DEV, "barrier", "barrier-gate")
