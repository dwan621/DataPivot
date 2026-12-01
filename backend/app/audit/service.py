from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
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


def _filters(
    stmt: Any,
    actor_id: str | None,
    action: str | None,
    resource_type: str | None,
    trace_id: str | None,
    start: datetime | None,
    end: datetime | None,
) -> Any:
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if action:
        stmt = stmt.where(AuditLog.action.like(f"%{action}%"))
    if resource_type:
        stmt = stmt.where(AuditLog.resource_type == resource_type)
    if trace_id:
        stmt = stmt.where(AuditLog.trace_id == trace_id)
    if start:
        stmt = stmt.where(AuditLog.created_at >= start)
    if end:
        stmt = stmt.where(AuditLog.created_at <= end)
    return stmt


def list_logs(
    db: Session,
    limit: int,
    offset: int,
    actor_id: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    trace_id: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> tuple[list[AuditLog], int]:
    base = select(AuditLog)
    count = select(func.count()).select_from(AuditLog)
    base = _filters(base, actor_id, action, resource_type, trace_id, start, end)
    count = _filters(count, actor_id, action, resource_type, trace_id, start, end)
    total = int(db.scalar(count) or 0)
    items = list(
        db.scalars(base.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit))
    )
    return items, total


def get_log(db: Session, log_id: str) -> AuditLog:
    try:
        key = uuid.UUID(log_id)
    except ValueError as exc:
        raise ApiError("invalid_id", "无效的审计 ID", status_code=400) from exc
    log = db.get(AuditLog, key)
    if log is None:
        raise ApiError("not_found", "审计日志不存在", status_code=404)
    return log
