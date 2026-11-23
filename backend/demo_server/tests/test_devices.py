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


@pytest.fixture(params=["memory", "redis"])
def transport(request, clock):
    if request.param == "memory":
        return devices.MemoryTransport(clock=clock)
    return devices.RedisTransport(FakeRedis(), clock=clock)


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
