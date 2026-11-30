from typing import Any

import structlog
from sqlalchemy.orm import Session

from app.models import AuditLog

_SECRET_KEYS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "credential",
)


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: (
                "***"
                if any(token in str(key).lower() for token in _SECRET_KEYS)
                else redact(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


class AuditService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(
        self,
        *,
        actor_type: str,
        action: str,
        actor_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        trace_id: str | None = None,
    ) -> None:
        try:
            self.db.add(
                AuditLog(
                    actor_type=actor_type,
                    actor_id=actor_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    before=redact(before),
                    after=redact(after),
                    ip=ip,
                    user_agent=user_agent,
                    trace_id=trace_id,
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()
            structlog.get_logger(__name__).exception(
                "audit_write_failed",
                action=action,
                resource_type=resource_type,
            )
