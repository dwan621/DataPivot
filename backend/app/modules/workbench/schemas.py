from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FavoriteCreate(BaseModel):
    resource_type: str = Field(min_length=1, max_length=32)
    resource_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=255)
    route: str | None = Field(default=None, max_length=255)


class FavoriteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    resource_type: str
    resource_id: str
    title: str
    route: str | None
    created_at: datetime


class SearchResult(BaseModel):
    type: str
    id: str
    title: str
    subtitle: str | None = None
    route: str | None = None


class SearchResponse(BaseModel):
    items: list[SearchResult]
    total: int
