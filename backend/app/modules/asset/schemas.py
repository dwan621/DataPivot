from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DirectoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=512)
    sort_order: int = 0


class DirectoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=512)
    sort_order: int | None = None


class DirectoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    parent_id: uuid.UUID | None
    description: str | None
    sort_order: int
    created_at: datetime
    children: list[DirectoryRead] = Field(default_factory=list)


DirectoryRead.model_rebuild()


class AssetCreate(BaseModel):
    directory_id: uuid.UUID
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    asset_type: Literal["table", "view", "metric", "api"]
    resource_id: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    owner: str | None = Field(default=None, max_length=128)
    department_id: uuid.UUID | None = None


class AssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    owner: str | None = Field(default=None, max_length=128)
    department_id: uuid.UUID | None = None


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    directory_id: uuid.UUID
    name: str
    code: str
    asset_type: str
    resource_id: str
    description: str | None
    owner: str | None
    department_id: uuid.UUID | None
    status: str
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AssetList(BaseModel):
    items: list[AssetRead]
    total: int


class PermissionRequestCreate(BaseModel):
    permissions: list[Literal["query", "download"]] = Field(default_factory=lambda: ["query"])
    valid_from: datetime
    valid_to: datetime
    reason: str | None = Field(default=None, max_length=512)


class PermissionRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    asset_id: uuid.UUID
    applicant_id: uuid.UUID
    department_id: uuid.UUID | None
    permissions: list[str]
    valid_from: datetime
    valid_to: datetime
    reason: str | None
    status: str
    approved_at: datetime | None
    created_at: datetime


class GrantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    asset_id: uuid.UUID
    subject_type: str
    subject_id: str
    permissions: list[str]
    valid_from: datetime
    valid_to: datetime
    status: str
