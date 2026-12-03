from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    sort_order: int = 0
    description: str | None = Field(default=None, max_length=512)
    status: str = Field(default="active", max_length=16)


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    sort_order: int | None = None
    description: str | None = Field(default=None, max_length=512)
    status: str | None = Field(default=None, max_length=16)


class DepartmentMove(BaseModel):
    parent_id: uuid.UUID | None = None


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    parent_id: uuid.UUID | None
    path: str
    sort_order: int
    description: str | None
    status: str
    created_at: datetime
    children: list[DepartmentRead] = Field(default_factory=list)


DepartmentRead.model_rebuild()


class FunctionResourceCreate(BaseModel):
    code: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    type: str = Field(default="menu", max_length=16)
    parent_id: uuid.UUID | None = None
    route: str | None = Field(default=None, max_length=255)
    icon: str | None = Field(default=None, max_length=64)
    sort_order: int = 0
    status: str = Field(default="active", max_length=16)


class FunctionResourceUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=128)
    name: str | None = Field(default=None, min_length=1, max_length=128)
    type: str | None = Field(default=None, max_length=16)
    route: str | None = Field(default=None, max_length=255)
    icon: str | None = Field(default=None, max_length=64)
    sort_order: int | None = None
    status: str | None = Field(default=None, max_length=16)


class FunctionResourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    type: str
    parent_id: uuid.UUID | None
    route: str | None
    icon: str | None
    sort_order: int
    status: str
    created_at: datetime
    children: list[FunctionResourceRead] = Field(default_factory=list)


FunctionResourceRead.model_rebuild()


class RoleFunctionGrant(BaseModel):
    resource_ids: list[uuid.UUID] = Field(default_factory=list)
