from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.incident.models import Alert, Incident, IncidentEvent
from app.modules.incident.schemas import AlertCreate


class IncidentService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_from_alert(self, payload: AlertCreate) -> Incident:
        alert = Alert(
            source_type=payload.source_type,
            source_id=payload.source_id,
            severity=payload.severity,
            title=payload.title,
            detail=payload.detail,
            status="open",
        )
        self.db.add(alert)
        self.db.flush()

        incident = Incident(
            code=f"INC-{datetime.now(UTC):%Y%m%d}-{uuid.uuid4().hex[:4].upper()}",
            title=payload.title,
            severity=payload.severity,
            status="open",
            source_type=payload.source_type,
            source_id=payload.source_id,
            summary=payload.title,
            payload=payload.detail,
        )
        self.db.add(incident)
        self.db.flush()
        self.db.add(
            IncidentEvent(
                incident_id=incident.id,
                event_type="alert_created",
                payload={"alert_id": str(alert.id), "detail": payload.detail},
            )
        )
        self.db.commit()
        self.db.refresh(incident)
        return incident

    def transition(
        self,
        incident_id: str,
        status: str,
        event_type: str,
        payload: dict | None = None,
    ) -> Incident:
        try:
            key = uuid.UUID(incident_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的事件 ID", status_code=400) from exc
        incident = self.db.get(Incident, key)
        if incident is None:
            raise ApiError("not_found", "事件不存在", status_code=404)
        incident.status = status
        if status == "resolved":
            incident.resolved_at = datetime.now(UTC)
        self.db.add(
            IncidentEvent(
                incident_id=incident.id,
                event_type=event_type,
                payload=payload or {},
            )
        )
        self.db.commit()
        self.db.refresh(incident)
        return incident

    def list_incidents(self, limit: int, offset: int) -> tuple[list[Incident], int]:
        total = int(self.db.scalar(select(func.count()).select_from(Incident)) or 0)
        items = list(
            self.db.scalars(
                select(Incident)
                .order_by(Incident.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def get_incident(self, incident_id: str) -> tuple[Incident, list[IncidentEvent]]:
        try:
            key = uuid.UUID(incident_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的事件 ID", status_code=400) from exc
        incident = self.db.get(Incident, key)
        if incident is None:
            raise ApiError("not_found", "事件不存在", status_code=404)
        events = list(
            self.db.scalars(
                select(IncidentEvent)
                .where(IncidentEvent.incident_id == incident.id)
                .order_by(IncidentEvent.created_at)
            )
        )
        return incident, events
