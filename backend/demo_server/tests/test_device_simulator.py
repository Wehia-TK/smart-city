"""The device simulator's protocol pieces: the same topics and tokens the firmware must use."""

import base64
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))

import device_simulator as sim
import iothub

KEY = base64.b64encode(b"device-key-for-tests-0123456789ab").decode()


def test_device_connection_string():
    host, device, key = sim.parse_device_connection_string(
        f"HostName=hub.azure-devices.net;DeviceId=staging-gate-node-01;SharedAccessKey={KEY}"
    )
    assert (host, device, key) == ("hub.azure-devices.net", "staging-gate-node-01", KEY)


def test_device_token_matches_the_service_side_scheme():
    token = sim.device_sas_token("hub.azure-devices.net", "staging-gate-node-01", KEY, expiry=1700000000)
    assert token == iothub.sas_token("hub.azure-devices.net/devices/staging-gate-node-01", KEY, expiry=1700000000)


def test_topics():
    assert sim.mqtt_username("hub.azure-devices.net", "d1") == "hub.azure-devices.net/d1/?api-version=2021-04-12"
    assert sim.telemetry_topic("d1").startswith("devices/d1/messages/events/")
    assert sim.parse_method_topic("$iothub/methods/POST/barrier/?$rid=7") == ("barrier", "7")
    assert sim.parse_method_topic("devices/d1/messages/devicebound/") is None
    assert sim.method_response_topic(200, "7") == "$iothub/methods/res/200/?$rid=7"


def test_barrier_method():
    barriers = {}
    assert sim.handle_method("barrier", {"target": "barrier-P1", "action": "open", "hold_s": 5}, barriers) == (
        200,
        {"ok": True},
    )
    assert "barrier-P1" in barriers
    assert sim.handle_method("barrier", {"target": "barrier-P9", "action": "open"}, barriers)[0] == 400
    assert sim.handle_method("reboot", {}, barriers)[0] == 404


def test_report_body_is_what_the_api_parses():
    body = sim.report_body({"P1-01": True, "P1-02": False}, ["barrier-P1"])
    event = {
        "eventType": iothub.EVENT_TELEMETRY,
        "subject": "devices/staging-gate-node-01",
        "data": {"body": base64.b64encode(json.dumps(body).encode()).decode()},
    }
    import devices

    t = iothub.IotHubTransport(None, devices.MemoryTransport(), prefix="staging")
    assert t.handle_event(event) == "gate-node-01"
    assert t.report("gate-node-01")["spots"] == {"P1-01": True, "P1-02": False}
    assert t.report("gate-node-01")["faults"] == ["barrier-P1"]
