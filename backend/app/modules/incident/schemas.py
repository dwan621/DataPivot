import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AlertCreate(BaseModel):
    source_type: str
    source_id: str
    severity: str = "P2"
    title: str
    detail: dict[str, Any] = Field(default_factory=dict)


class IncidentEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    payload: dict[str, Any]
    created_at: datetime


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    severity: str
    status: str
    source_type: str
    source_id: str
    summary: str | None
    created_at: datetime
    resolved_at: datetime | None


class IncidentDetail(IncidentRead):
    payload: dict[str, Any]
    events: list[IncidentEventRead]


class FaultInjectionResult(BaseModel):
    deleted: int
