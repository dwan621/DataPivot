from fastapi.testclient import TestClient

from app.modules.admin.health import get_checks


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "datapivot-api"
    assert body["version"] == "0.1.0-test"


def test_readyz_reports_dependencies(client):
    response = client.get("/readyz")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "database" in body["checks"]
    assert "redis" in body["checks"]


def test_readyz_returns_503_when_dependency_fails(app):
    def fail_database() -> None:
        raise RuntimeError("database down")

    app.dependency_overrides[get_checks] = lambda: {
        "database": fail_database,
        "redis": lambda: None,
    }
    response = TestClient(app).get("/readyz")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["checks"]["database"].startswith("error:")
    assert body["checks"]["redis"] == "ok"
