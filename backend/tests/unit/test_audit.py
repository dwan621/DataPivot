from sqlalchemy import select

from app.db import get_session_factory
from app.models import AuditLog


def _login(client, username: str = "ops", password: str = "DataPivot@2026"):
    return client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )


def test_login_writes_audit(client, seeded_user):
    _login(client)
    with get_session_factory()() as db:
        rows = (
            db.execute(select(AuditLog).where(AuditLog.action == "auth.login"))
            .scalars()
            .all()
        )
        assert len(rows) == 1
        assert rows[0].actor_type == "user"
        assert rows[0].actor_id == str(seeded_user.id)


def test_trace_id_header(client):
    response = client.get("/healthz", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"


def test_audit_redacts_secrets(client, seeded_user):
    _login(client)
    with get_session_factory()() as db:
        payload = db.execute(
            select(AuditLog.after).where(AuditLog.action == "auth.login")
        ).scalar_one()
        assert "DataPivot@2026" not in str(payload)


def test_audit_service_redacts_password_fields():
    from app.audit.service import redact

    assert redact({"password": "x", "nested": {"token": "y"}}) == {
        "password": "***",
        "nested": {"token": "***"},
    }
