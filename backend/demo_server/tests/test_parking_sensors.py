"""P1's spots come from the access node's IR sensors; P3 stays simulated."""

import pytest

import app as server
import devices
from seed import DEMO_PASSWORD

DEV = "gate-node-01"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "DB", server.seed_data())
    monkeypatch.setattr(server, "transport", devices.MemoryTransport())
    server.NODE_CACHE.clear()
    return server.app.test_client()


def login(client, email="omar@demo.sc"):
    token = client.post("/api/login", json={"email": email, "password": DEMO_PASSWORD}).get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


def parking(client):
    return client.get("/api/parking", headers=login(client)).get_json()


def spot(data, sid):
    return next(s for s in data["spots"] if s["id"] == sid)


def lot(data, lid):
    return next(item for item in data["lots"] if item["id"] == lid)


def report(spots=None, faults=None):
    server.transport.touch(DEV, spots=spots, faults=faults)
    server.NODE_CACHE.clear()


def test_live_sensor_drives_p1_spots(client):
    report({"P1-01": True, "P1-02": False})
    data = parking(client)
    assert (spot(data, "P1-01")["occupied"], spot(data, "P1-01")["sensor"]) == (True, "live")
    assert (spot(data, "P1-02")["occupied"], spot(data, "P1-02")["sensor"]) == (False, "live")
    # P1-01 has a car, P1-03 is the seeded reservation: P1-02 and P1-04 are free
    assert lot(data, "P1")["free"] == 2


def test_offline_node_falls_back(client):
    data = parking(client)
    p1 = [s for s in data["spots"] if s["zone"] == "P1"]
    assert {s["sensor"] for s in p1} == {"offline"}
    assert not any(s["occupied"] for s in p1)  # no reservation has entered yet


def test_p3_still_simulated_and_p1_never_flips(client, monkeypatch):
    monkeypatch.setattr(server.random, "random", lambda: 0.0)  # every simulated spot flips on each call
    first, second = parking(client), parking(client)

    def p1(d):
        return [s["occupied"] for s in d["spots"] if s["zone"] == "P1"]

    def p3(d):
        return [s["occupied"] for s in d["spots"] if s["zone"] == "P3"]

    assert p1(first) == p1(second)
    assert p3(first) != p3(second)
    assert {s["sensor"] for s in first["spots"] if s["zone"] == "P3"} == {"simulated"}


def test_reservation_skips_sensed_occupied_spot(client):
    report({"P1-01": True, "P1-02": True})
    res = client.post(
        "/api/parking/reservations", json={"lot": "P1", "hours": 2, "start_in_hours": 0}, headers=login(client)
    )
    assert res.status_code == 201 and res.get_json()["spot"] == "P1-04"


def test_reservation_refused_when_every_free_spot_has_a_car(client):
    report({"P1-01": True, "P1-02": True, "P1-04": True})
    res = client.post(
        "/api/parking/reservations", json={"lot": "P1", "hours": 2, "start_in_hours": 0}, headers=login(client)
    )
    assert res.status_code == 409


def test_barrier_faults_exposed(client):
    report(faults=["barrier-P1", "barrier-gate"])
    data = parking(client)
    assert lot(data, "P1")["barrier_fault"] is True and data["gate_barrier_fault"] is True
    report(faults=[])
    data = parking(client)
    assert lot(data, "P1")["barrier_fault"] is False and data["gate_barrier_fault"] is False


def test_parking_uses_the_cache(client, monkeypatch):
    calls = []
    real = server.transport.report
    monkeypatch.setattr(server.transport, "report", lambda device: calls.append(device) or real(device))
    parking(client)
    parking(client)
    assert calls.count(DEV) == 1
