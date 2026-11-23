import time

import pytest

import app as server
import devices
from seed import DEMO_PASSWORD

DEV = "gate-node-01"


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(monkeypatch, clock):
    monkeypatch.setattr(server, "DB", server.seed_data())          # fresh data for every test
    monkeypatch.setattr(server, "transport", devices.MemoryTransport(clock=clock))
    return server.app.test_client()


def login(client, email):
    token = client.post("/api/login", json={"email": email, "password": DEMO_PASSWORD}).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def scan(client, token, location=None):
    body = {"token": token, **({"location": location} if location else {})}
    return client.post("/api/gate/scan", json=body, headers=login(client, "gate@demo.sc")).get_json()


def reservation_token(client, lot):
    omar = login(client, "omar@demo.sc")
    res = client.post("/api/parking/reservations", json={"lot": lot, "hours": 2, "start_in_hours": 0}, headers=omar)
    assert res.status_code == 201, res.get_json()
    return client.get(f"/api/parking/reservations/{res.get_json()['id']}/qr", headers=omar).get_json()["token"]


def member_token(client):
    return client.get("/api/qr/member/u-omar", headers=login(client, "omar@demo.sc")).get_json()["token"]


def visitor_pass(client):
    omar = login(client, "omar@demo.sc")
    pid = client.post("/api/passes", json={"type": "visitor", "name": "Guest"}, headers=omar).get_json()["id"]
    return pid, client.get(f"/api/passes/{pid}/qr", headers=omar).get_json()["token"]


def commands():
    return server.transport.take_commands(DEV)


@pytest.mark.parametrize("lot", ["P1"])
def test_granted_lot_scan_queues_that_barrier(client, lot):
    server.transport.touch(DEV)
    result = scan(client, reservation_token(client, lot), lot)
    assert result["decision"] == "granted" and result["barrier"] == "queued"
    (cmd,) = commands()
    assert (cmd["target"], cmd["action"], cmd["hold_s"]) == (f"barrier-{lot}", "open", 5)


def test_offline_device_still_grants(client):
    result = scan(client, reservation_token(client, "P1"), "P1")
    assert result["decision"] == "granted" and result["barrier"] == "offline"


def test_stale_command_not_delivered(client, clock):
    scan(client, reservation_token(client, "P1"), "P1")          # device never polled: offline
    clock.t += devices.COMMAND_TTL_S + 1
    assert commands() == []


def test_p1_reservation_at_main_gate_queues_nothing(client):
    server.transport.touch(DEV)
    result = scan(client, reservation_token(client, "P1"), "gate")
    assert result["decision"] == "denied" and "barrier" not in result
    assert commands() == []


def test_p2_is_gone(client):
    omar = login(client, "omar@demo.sc")
    res = client.post("/api/parking/reservations", json={"lot": "P2", "hours": 2, "start_in_hours": 0}, headers=omar)
    assert res.status_code == 400
    lots = client.get("/api/parking", headers=omar).get_json()["lots"]
    assert [l["id"] for l in lots] == ["P1", "P3"]
    assert next(l for l in lots if l["id"] == "P1")["total"] == 4


def test_unknown_scanner_location_is_rejected(client):
    server.transport.touch(DEV)
    guard = login(client, "gate@demo.sc")
    for location in ("P2", "nowhere"):
        res = client.post("/api/gate/scan", json={"token": member_token(client), "location": location}, headers=guard)
        assert res.status_code == 400
    assert commands() == []


def test_invalid_qr_queues_nothing(client):
    server.transport.touch(DEV)
    for location in ("P1", "gate"):
        assert scan(client, "SC1.m.u-omar.9999999999.deadbeefdeadbeef", location)["decision"] == "denied"
    assert commands() == []


def test_main_gate_member_scan_queues_barrier_gate(client):
    server.transport.touch(DEV)
    for location in ("gate", None):                              # no location means the main gate
        result = scan(client, member_token(client), location)
        assert result["decision"] == "granted" and result["barrier"] == "queued"
    assert [(c["target"], c["action"]) for c in commands()] == [("barrier-gate", "open")] * 2


def test_main_gate_visitor_pass_queues_barrier_gate(client):
    server.transport.touch(DEV)
    _, token = visitor_pass(client)
    assert scan(client, token, "gate")["barrier"] == "queued"
    assert [c["target"] for c in commands()] == ["barrier-gate"]


def test_main_gate_revoked_pass_queues_nothing(client):
    server.transport.touch(DEV)
    pid, token = visitor_pass(client)
    client.delete(f"/api/passes/{pid}", headers=login(client, "omar@demo.sc"))
    result = scan(client, token, "gate")
    assert result["decision"] == "denied" and "barrier" not in result
    assert commands() == []


def test_clubhouse_scan_queues_nothing(client):
    server.transport.touch(DEV)
    result = scan(client, member_token(client), "clubhouse")
    assert "barrier" not in result
    assert commands() == []


def test_transport_error_does_not_break_scan(client, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("redis down")

    monkeypatch.setattr(server.transport, "send_command", broken)
    result = scan(client, reservation_token(client, "P1"), "P1")
    assert result["decision"] == "granted" and result["barrier"] == "offline"


def test_manual_gate_open_queues_barrier_gate(client):
    server.transport.touch(DEV)
    res = client.post("/api/gate/open", json={"reason": "Ambulance"}, headers=login(client, "gate@demo.sc"))
    assert res.status_code == 200 and res.get_json()["barrier"] == "queued"
    assert [(c["target"], c["action"]) for c in commands()] == [("barrier-gate", "open")]


def _delivery(client):
    guard = login(client, "gate@demo.sc")
    return client.post("/api/deliveries", json={"unit": "C-302", "company": "Talabat"}, headers=guard).get_json()["id"]


def test_approved_delivery_queues_barrier_gate(client):
    server.transport.touch(DEV)
    did = _delivery(client)
    res = client.post(f"/api/deliveries/{did}/respond", json={"approve": True}, headers=login(client, "omar@demo.sc"))
    assert res.status_code == 200 and res.get_json()["barrier"] == "queued"
    assert [c["target"] for c in commands()] == ["barrier-gate"]


def test_rejected_delivery_queues_nothing(client):
    server.transport.touch(DEV)
    did = _delivery(client)
    res = client.post(f"/api/deliveries/{did}/respond", json={"approve": False}, headers=login(client, "omar@demo.sc"))
    assert res.status_code == 200 and "barrier" not in res.get_json()
    assert commands() == []
