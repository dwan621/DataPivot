from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TicketType = Literal[
    "api_review", "asset_permission", "push_work_order", "quality_whitelist"
]


class TicketCreate(BaseModel):
    ticket_type: TicketType
    business_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=255)
    department_id: uuid.UUID | None = None
    payload: dict = Field(default_factory=dict)


class TicketActionRequest(BaseModel):
    note: str | None = Field(default=None, max_length=512)


class TicketActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    actor_id: uuid.UUID
    note: str | None
    created_at: datetime


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_type: str
    business_id: str
    title: str
    status: str
    applicant_id: uuid.UUID
    department_id: uuid.UUID | None
    payload: dict
    created_at: datetime
    updated_at: datetime
    actions: list[TicketActionRead] = Field(default_factory=list)


class TicketList(BaseModel):
    items: list[TicketRead]
    total: int
