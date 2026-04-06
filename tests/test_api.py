import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MANIFOLD_API_KEY", "test")
    monkeypatch.setenv("BRAVE_SEARCH_API_KEY", "test")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    import importlib
    import bot.config
    importlib.reload(bot.config)
    import bot.main
    importlib.reload(bot.main)
    app = bot.main.create_app()
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_dashboard_returns_state(client):
    r = client.get("/api/dashboard")
    assert r.status_code == 200
    data = r.json()
    assert "balance" in data
    assert "recent_trades" in data
    assert "bot_status" in data


def test_trades_endpoint(client):
    r = client.get("/api/trades")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_thinking_endpoint(client):
    r = client.get("/api/thinking")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_events_endpoint(client):
    r = client.get("/api/events")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
