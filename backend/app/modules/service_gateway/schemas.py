import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DataApiCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=128)
    type: str = "metric"
    metric_code: str | None = None
    sql_template: str | None = None
    params_schema: dict[str, Any] = Field(default_factory=dict)
    cache_ttl: int = 60
    rate_limit_per_min: int = 60


class DataApiRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    type: str
    metric_code: str | None
    sql_template: str | None
    params_schema: dict[str, Any]
    status: str
    version: int
    cache_ttl: int
    rate_limit_per_min: int


class DataApiUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    status: str | None = None
    metric_code: str | None = None
    sql_template: str | None = None
    params_schema: dict[str, Any] | None = None
    cache_ttl: int | None = Field(default=None, ge=0)
    rate_limit_per_min: int | None = Field(default=None, ge=1)


class ApiKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    status: str
    created_at: datetime


class ApiKeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)


class ApiKeyCreated(BaseModel):
    id: uuid.UUID
    name: str
    key: str
    key_prefix: str


class InvokeRequest(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)


class InvokeResponse(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    cached: bool = False


class ApiCallLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    api_id: uuid.UUID
    status: str
    latency_ms: float
    rows: int
    cache_hit: bool
    error: str | None
    created_at: datetime
