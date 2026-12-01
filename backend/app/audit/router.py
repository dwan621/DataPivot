from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.audit import service
from app.audit.schemas import AuditLogRead
from app.models import User
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/audit-logs", tags=["audit"])
AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


@router.get("/export.csv")
def export_logs(
    db: DbDep,
    _: AdminUser,
    actor_id: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    trace_id: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> StreamingResponse:
    items, _total = service.list_logs(
        db,
        limit=10000,
        offset=0,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        trace_id=trace_id,
        start=start,
        end=end,
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "created_at",
            "actor_type",
            "actor_id",
            "action",
            "resource_type",
            "resource_id",
            "ip",
            "trace_id",
        ]
    )
    for log in items:
        writer.writerow(
            [
                str(log.id),
                log.created_at.isoformat(),
                log.actor_type,
                log.actor_id,
                log.action,
                log.resource_type,
                log.resource_id,
                log.ip,
                log.trace_id,
            ]
        )
    content = "\ufeff" + buffer.getvalue()
    return StreamingResponse(
        io.BytesIO(content.encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=audit-logs.csv"},
    )


@router.get("")
def list_logs(
    db: DbDep,
    _: AdminUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
    actor_id: str | None = None,
    action: str | None = None,
    resource_type: str | None = None,
    trace_id: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, Any]:
    items, total = service.list_logs(
        db,
        limit=page_size,
        offset=(page - 1) * page_size,
        actor_id=actor_id,
        action=action,
        resource_type=resource_type,
        trace_id=trace_id,
        start=start,
        end=end,
    )
    return {
        "items": [AuditLogRead.model_validate(item) for item in items],
        "total": total,
    }


@router.get("/{log_id}", response_model=AuditLogRead)
def get_log(log_id: str, db: DbDep, _: AdminUser) -> AuditLogRead:
    return AuditLogRead.model_validate(service.get_log(db, log_id))
