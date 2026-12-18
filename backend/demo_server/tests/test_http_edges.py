"""CORS and the health endpoint: what the web app and the deploy pipeline's smoke test rely on."""
import pytest

import app as server
import config

ORIGIN = "https://app.example.com"


@pytest.fixture
def client():
    return server.app.test_client()


@pytest.fixture
def production_cors(monkeypatch):
    cfg = config.load({"SC_ENV": "production", "SC_SECRET": "x" * 40, "SC_CORS_ORIGINS": ORIGIN,
                       "SC_VERSION": "tree123"})
    monkeypatch.setattr(server, "CONFIG", cfg)
    return cfg


def test_development_allows_any_origin(client):
    res = client.get("/api/health", headers={"Origin": "http://localhost:8080"})
    assert res.headers["Access-Control-Allow-Origin"] == "*"


def test_production_echoes_an_allowed_origin(client, production_cors):
    res = client.get("/api/health", headers={"Origin": ORIGIN})
    assert res.headers["Access-Control-Allow-Origin"] == ORIGIN
    assert "Origin" in res.headers.get("Vary", "")


def test_production_gives_no_cors_headers_to_other_origins(client, production_cors):
    res = client.get("/api/health", headers={"Origin": "https://evil.example.net"})
    assert "Access-Control-Allow-Origin" not in res.headers


def test_preflight_from_an_allowed_origin(client, production_cors):
    res = client.options("/api/login", headers={"Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
    assert res.status_code in (200, 204)   # Flask answers OPTIONS itself for existing routes
    assert res.headers["Access-Control-Allow-Origin"] == ORIGIN
    assert "POST" in res.headers["Access-Control-Allow-Methods"]


def test_health_reports_version_environment_and_database(client, production_cors):
    body = client.get("/api/health").get_json()
    assert body["ok"] is True
    assert body["version"] == "tree123"
    assert body["environment"] == "production"
    assert body["storage"] == "file"
    assert body["database"] == "ok"
    assert body["device_transport"] == "memory"


def test_health_reports_a_database_failure(client, monkeypatch):
    def down():
        raise ConnectionError("database unreachable")
    monkeypatch.setattr(server.STORE, "ping", down)
    monkeypatch.setattr(server, "STORE_ERROR", None)
    body = client.get("/api/health").get_json()
    assert body["database"] == "error"
    assert body["store_error"].startswith("ConnectionError")
