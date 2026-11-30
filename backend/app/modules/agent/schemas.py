import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AgentRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    status: str
    stage: str
    root_cause: dict[str, Any] | None
    evidence_ids: list[str]
    plan: dict[str, Any] | None
    risk_review: dict[str, Any] | None
    created_at: datetime


class AgentStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    step_index: int
    node: str
    status: str
    output: dict[str, Any] | None
    started_at: datetime | None
