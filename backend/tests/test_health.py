from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_does_not_touch_database() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_with_database(monkeypatch) -> None:
    monkeypatch.setattr("app.main.ping", lambda: None)
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_without_database(monkeypatch) -> None:
    def boom() -> None:
        raise RuntimeError("database unavailable")

    monkeypatch.setattr("app.main.ping", boom)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"