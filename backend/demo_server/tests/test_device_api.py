import pytest

import app as server
import devices

KEY = {"X-Device-Key": "demo-device-key"}
DEV = "gate-node-01"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "transport", devices.MemoryTransport())
    return server.app.test_client()


def test_poll_requires_key(client):
    server.transport.send_command(DEV, "barrier-P1", "open")
    assert client.get(f"/api/device/{DEV}/poll").status_code == 401
    assert client.get(f"/api/device/{DEV}/poll", headers={"X-Device-Key": "wrong"}).status_code == 401
    assert client.get("/api/device/unknown-node/poll", headers=KEY).status_code == 401
    # the rejected polls consumed nothing
    assert len(client.get(f"/api/device/{DEV}/poll", headers=KEY).get_json()["commands"]) == 1


def test_poll_returns_and_consumes_commands(client):
    sent = server.transport.send_command(DEV, "barrier-P1", "open", hold_s=5)
    first = client.get(f"/api/device/{DEV}/poll", headers=KEY).get_json()
    assert [c["id"] for c in first["commands"]] == [sent["id"]]
    assert first["commands"][0]["target"] == "barrier-P1"
    assert client.get(f"/api/device/{DEV}/poll", headers=KEY).get_json() == {"commands": []}


def test_poll_marks_device_online(client):
    assert not devices.is_online(server.transport, DEV)
    assert client.get(f"/api/device/{DEV}/poll", headers=KEY).status_code == 200
    assert devices.is_online(server.transport, DEV)


def test_ack_records_status(client):
    sent = server.transport.send_command(DEV, "barrier-P1", "open")
    res = client.post(f"/api/device/{DEV}/ack", json={"command_id": sent["id"], "ok": True}, headers=KEY)
    assert res.status_code == 200 and res.get_json() == {"ok": True}
    assert server.transport.ack_status(sent["id"]) is True


def test_ack_requires_key(client):
    sent = server.transport.send_command(DEV, "barrier-P1", "open")
    res = client.post(f"/api/device/{DEV}/ack", json={"command_id": sent["id"], "ok": True})
    assert res.status_code == 401
    assert server.transport.ack_status(sent["id"]) is None


def test_poll_does_not_reload_db(client, monkeypatch):
    def boom():
        raise AssertionError("poll must not reload the DB blob")

    monkeypatch.setattr(server.STORE, "shared", True)   # behave like a shared store (Redis, PostgreSQL)
    monkeypatch.setattr(server, "load", boom)
    monkeypatch.setattr(server, "_loaded_at", 0)   # stale, so an ordinary GET would reload
    assert client.get(f"/api/device/{DEV}/poll", headers=KEY).status_code == 200
    # writes always reload, so the ack route must skip it too
    assert client.post(f"/api/device/{DEV}/ack", json={"command_id": "x", "ok": True}, headers=KEY).status_code == 200


def test_health_reports_how_many_devices_have_keys(client, monkeypatch):
    monkeypatch.delenv("SC_DEVICE_KEYS", raising=False)
    assert client.get("/api/health").get_json()["devices_configured"] == 0
    monkeypatch.setenv("SC_DEVICE_KEYS", "gate-node-01=k1")
    body = client.get("/api/health").get_json()
    assert body["devices_configured"] == 1 and "k1" not in str(body)


def test_poll_records_spots_and_faults(client):
    res = client.get(f"/api/device/{DEV}/poll?spots=P1-01:1&faults=barrier-P1", headers=KEY)
    assert res.status_code == 200
    assert devices.node_state(server.transport, DEV) == {"spots": {"P1-01": True}, "faults": ["barrier-P1"]}


def test_poll_ignores_malformed_report(client):
    sent = server.transport.send_command(DEV, "barrier-P1", "open")
    res = client.get(f"/api/device/{DEV}/poll?spots=%25%25%25&faults=;;", headers=KEY)
    assert res.status_code == 200 and [c["id"] for c in res.get_json()["commands"]] == [sent["id"]]
    assert devices.node_state(server.transport, DEV) == {"spots": {}, "faults": []}
