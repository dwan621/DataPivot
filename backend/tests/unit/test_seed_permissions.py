from sqlalchemy import select

from app.db import get_session_factory
from app.models import Permission, Role


def _permission_codes(role: Role) -> set[str]:
    return {permission.code for permission in role.permissions}


def test_seed_aligns_dashboard_and_governance_permissions(seed_runner):
    seed_runner()

    with get_session_factory()() as db:
        viewer = db.scalar(select(Role).where(Role.code == "viewer"))
        ops = db.scalar(select(Role).where(Role.code == "ops"))
        assert viewer is not None
        assert ops is not None
        assert "dashboard:read" in _permission_codes(viewer)
        assert "governance:write" in _permission_codes(ops)
        assert db.scalar(select(Permission).where(Permission.code == "ai:read")) is None


def test_viewer_can_read_dashboard(client, seed_runner):
    seed_runner()
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "viewer", "password": "123456"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    response = client.get(
        "/api/v1/dashboards/project-ops",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text


def test_viewer_cannot_read_system_pages(client, seed_runner):
    seed_runner()
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "viewer", "password": "123456"},
    )
    token = login.json()["access_token"]

    response = client.get(
        "/api/v1/users",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
