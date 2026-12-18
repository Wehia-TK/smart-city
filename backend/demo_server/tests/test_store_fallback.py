import urllib.error

import pytest

import app as server


@pytest.fixture(autouse=True)
def clean_error(monkeypatch):
    monkeypatch.setattr(server, "STORE_ERROR", None)


def down(*args, **kwargs):
    raise urllib.error.URLError("redis unreachable")


def test_safe_load_returns_fallback_when_load_fails(monkeypatch):
    monkeypatch.setattr(server, "load", down)
    assert server.safe_load("keep") == "keep"
    assert server.STORE_ERROR.startswith("URLError")


def test_safe_load_clears_error_after_recovery(monkeypatch):
    monkeypatch.setattr(server, "load", down)
    server.safe_load("keep")
    monkeypatch.setattr(server, "load", lambda: {"ok": 1})
    assert server.safe_load("keep") == {"ok": 1}
    assert server.STORE_ERROR is None


def test_requests_survive_a_redis_outage(monkeypatch):
    monkeypatch.setattr(server.STORE, "shared", True)  # behave like a shared store (Redis, PostgreSQL)
    monkeypatch.setattr(server, "load", down)
    monkeypatch.setattr(server, "_loaded_at", 0)
    client = server.app.test_client()
    assert client.get("/api/demo/accounts").status_code == 200
    health = client.get("/api/health").get_json()
    assert health["ok"] is True and health["store_error"].startswith("URLError")


def test_commit_survives_a_failed_save(monkeypatch):
    monkeypatch.setattr(server, "save", down)
    server.commit()
    assert server.STORE_ERROR.startswith("URLError")


def test_file_store_is_ephemeral_only_on_vercel(tmp_path):
    from store import make_store

    path = str(tmp_path / "data.json")
    assert make_store({}, path).kind == "file"
    assert make_store({"VERCEL": "1"}, path).kind == "ephemeral"
