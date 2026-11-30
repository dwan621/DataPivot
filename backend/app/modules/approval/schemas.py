import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    incident_id: uuid.UUID
    type: str
    status: str
    requested_by: str | None
    decided_by: str | None
    comment: str | None
    created_at: datetime
    decided_at: datetime | None


class ApprovalDecision(BaseModel):
    decision: Literal["approve", "reject"]
    comment: str | None = None
