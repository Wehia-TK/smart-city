import pytest

import devices


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class FakeRedis:
    """Just enough of Redis for RedisTransport: RPUSH, EXPIRE, LPOP key count, SET ... EX, GET."""

    def __init__(self):
        self.lists, self.kv = {}, {}

    def __call__(self, *cmd):
        op = cmd[0].upper()
        if op == "RPUSH":
            self.lists.setdefault(cmd[1], []).append(cmd[2])
            return len(self.lists[cmd[1]])
        if op == "EXPIRE":
            return 1
        if op == "LPOP":
            lst = self.lists.get(cmd[1], [])
            n = int(cmd[2]) if len(cmd) > 2 else 1
            taken, lst[:] = lst[:n], lst[n:]
            return taken or None
        if op == "SET":
            self.kv[cmd[1]] = cmd[2]
            return "OK"
        if op == "GET":
            return self.kv.get(cmd[1])
        raise AssertionError(f"unexpected redis command {cmd}")


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture(params=["memory", "redis", "postgres"])
def transport(request, clock):
    if request.param == "memory":
        return devices.MemoryTransport(clock=clock)
    if request.param == "redis":
        return devices.RedisTransport(FakeRedis(), clock=clock)
    pg = request.getfixturevalue("pg_store")  # skipped without SC_TEST_DATABASE_URL
    return devices.PostgresTransport(pg.connection, clock=clock)


def test_send_then_take_returns_command_once(transport):
    sent = transport.send_command("gate-node-01", "barrier-P1", "open", hold_s=5)
    taken = transport.take_commands("gate-node-01")
    assert [c["id"] for c in taken] == [sent["id"]]
    assert taken[0]["target"] == "barrier-P1" and taken[0]["action"] == "open" and taken[0]["hold_s"] == 5
    assert transport.take_commands("gate-node-01") == []


def test_take_drops_commands_older_than_ttl(transport, clock):
    transport.send_command("gate-node-01", "barrier-P1", "open")
    clock.t += devices.COMMAND_TTL_S + 1
    assert transport.take_commands("gate-node-01") == []


def test_commands_are_per_device(transport):
    transport.send_command("gate-node-01", "barrier-P1", "open")
    assert transport.take_commands("other-node") == []
    assert len(transport.take_commands("gate-node-01")) == 1


def test_take_records_last_seen(transport, clock):
    assert transport.last_seen("gate-node-01") is None
    transport.take_commands("gate-node-01")
    assert transport.last_seen("gate-node-01") == clock.t


def test_is_online_window(transport, clock):
    assert not devices.is_online(transport, "gate-node-01", clock=clock)
    transport.touch("gate-node-01")
    clock.t += 4
    assert devices.is_online(transport, "gate-node-01", clock=clock)
    clock.t += 2
    assert not devices.is_online(transport, "gate-node-01", clock=clock)


def test_ack_status(transport):
    sent = transport.send_command("gate-node-01", "barrier-P1", "open")
    assert transport.ack_status(sent["id"]) is None
    transport.ack("gate-node-01", sent["id"], True)
    assert transport.ack_status(sent["id"]) is True


def test_device_key_from_env():
    assert devices.device_key("gate-node-01", {"SC_DEVICE_KEYS": "gate-node-01=k1,x=k2"}) == "k1"
    assert devices.device_key("nope", {"SC_DEVICE_KEYS": "gate-node-01=k1"}) is None
    assert devices.device_key("gate-node-01", {}) == "demo-device-key"
    assert devices.device_key("gate-node-01", {"VERCEL": "1"}) is None
    assert devices.device_key("gate-node-01", {"SC_ENV": "staging"}) is None
    assert devices.device_key("gate-node-01", {"SC_ENV": "production"}) is None


def test_device_for_target():
    for module in ("barrier-gate", "barrier-P1"):
        assert devices.device_for_target(module) == "gate-node-01"
    assert devices.device_for_target("barrier-P2") is None
    assert devices.device_for_target("barrier-P9") is None
    assert devices.device_for_target("barrier-clubhouse") is None


def test_device_key_tolerates_pasted_whitespace_and_quotes():
    assert devices.device_key("gate-node-01", {"SC_DEVICE_KEYS": " gate-node-01 = k1 \n"}) == "k1"
    assert devices.device_key("gate-node-01", {"SC_DEVICE_KEYS": '"gate-node-01=k1"'}) == "k1"
    assert devices.device_key("x", {"SC_DEVICE_KEYS": "gate-node-01=k1, x=k2\r\n"}) == "k2"


def test_configured_devices_lists_ids_only():
    assert devices.configured_devices({"SC_DEVICE_KEYS": "gate-node-01=k1, x=k2"}) == ["gate-node-01", "x"]
    assert devices.configured_devices({}) == []


def test_parse_node_report():
    spots, faults = devices.parse_node_report(
        "gate-node-01", "P1-01:1,P1-02:0,P9-01:1,junk,P1-03:7", "barrier-P1,barrier-P2,x"
    )
    assert spots == {"P1-01": True, "P1-02": False}
    assert faults == ["barrier-P1"]
    assert devices.parse_node_report("gate-node-01", None, None) == ({}, [])
    assert devices.parse_node_report("unknown-node", "P1-01:1", "barrier-P1") == ({}, [])


def test_touch_stores_spots_and_faults_with_heartbeat(transport, clock):
    transport.touch("gate-node-01", spots={"P1-01": True}, faults=["barrier-P1"])
    assert transport.report("gate-node-01") == {"ts": clock.t, "spots": {"P1-01": True}, "faults": ["barrier-P1"]}
    assert transport.last_seen("gate-node-01") == clock.t


def test_take_commands_records_the_report(transport):
    transport.take_commands("gate-node-01", spots={"P1-02": False}, faults=[])
    assert transport.report("gate-node-01")["spots"] == {"P1-02": False}


def test_node_state_empty_when_offline(transport, clock):
    transport.touch("gate-node-01", spots={"P1-01": True}, faults=["barrier-P1"])
    assert devices.node_state(transport, "gate-node-01", clock=clock) == {
        "spots": {"P1-01": True},
        "faults": ["barrier-P1"],
    }
    clock.t += devices.NODE_STATE_WINDOW_S + 1
    assert devices.node_state(transport, "gate-node-01", clock=clock) == {"spots": {}, "faults": []}


def test_node_state_survives_one_slow_poll(transport, clock):
    """Polls every 2 s with a 10 s timeout: one slow poll must not drop P1 to the fallback."""
    transport.touch("gate-node-01", spots={"P1-01": True})
    clock.t += 10
    assert devices.node_state(transport, "gate-node-01", clock=clock)["spots"] == {"P1-01": True}
    assert not devices.is_online(transport, "gate-node-01", clock=clock)  # the queued/offline label stays strict


def test_redis_poll_is_two_commands(clock):
    fake, calls = FakeRedis(), []

    def counting(*cmd):
        calls.append(cmd[0])
        return fake(*cmd)

    devices.RedisTransport(counting, clock=clock).take_commands("gate-node-01", spots={"P1-01": True}, faults=[])
    assert calls == ["LPOP", "SET"]


def test_old_plain_heartbeat_value_still_reads(clock):
    fake = FakeRedis()
    fake("SET", "sc:seen:gate-node-01", "123.5", "EX", 30)
    t = devices.RedisTransport(fake, clock=clock)
    assert t.last_seen("gate-node-01") == 123.5
    assert t.report("gate-node-01") == {"ts": 123.5, "spots": {}, "faults": []}


def test_iot_hub_presence_survives_every_storage(transport):
    transport.touch("gate-node-01", {"P1-01": True}, [], online=False)
    assert transport.report("gate-node-01")["online"] is False
    transport.touch("gate-node-01", {"P1-01": True}, [])
    assert "online" not in transport.report("gate-node-01")  # a polling node has no presence flag
