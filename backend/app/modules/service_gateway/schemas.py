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
    mode: str = "script"
    directory_id: uuid.UUID | None = None
    asset_id: uuid.UUID | None = None
    request_path: str | None = None
    response_mode: str = "list"
    field_format: str = "default"
    request_fields: list[dict[str, Any]] = Field(default_factory=list)
    response_fields: list[dict[str, Any]] = Field(default_factory=list)
    pagination: dict[str, Any] = Field(default_factory=dict)
    variables: dict[str, Any] = Field(default_factory=dict)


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
    mode: str = "script"
    directory_id: uuid.UUID | None = None
    asset_id: uuid.UUID | None = None
    request_path: str | None = None
    response_mode: str = "list"
    field_format: str = "default"
    request_fields: list[dict[str, Any]] = Field(default_factory=list)
    response_fields: list[dict[str, Any]] = Field(default_factory=list)
    pagination: dict[str, Any] = Field(default_factory=dict)
    variables: dict[str, Any] = Field(default_factory=dict)
    review_status: str = "draft"
    publish_status: str = "offline"


class DataApiUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    status: str | None = None
    metric_code: str | None = None
    sql_template: str | None = None
    params_schema: dict[str, Any] | None = None
    cache_ttl: int | None = Field(default=None, ge=0)
    rate_limit_per_min: int | None = Field(default=None, ge=1)
    mode: str | None = None
    directory_id: uuid.UUID | None = None
    asset_id: uuid.UUID | None = None
    request_path: str | None = None
    response_mode: str | None = None
    field_format: str | None = None
    request_fields: list[dict[str, Any]] | None = None
    response_fields: list[dict[str, Any]] | None = None
    pagination: dict[str, Any] | None = None
    variables: dict[str, Any] | None = None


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


class ServiceDirectoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    description: str | None = None


class ServiceDirectoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    code: str
    parent_id: uuid.UUID | None
    description: str | None


class ApplicationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    owner: str | None = None


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    code: str
    app_key: str
    status: str
    owner: str | None


class ApplicationCreated(ApplicationRead):
    app_secret: str = ""


class SubscriptionCreate(BaseModel):
    api_code: str
    application_id: uuid.UUID
    valid_from: datetime
    valid_to: datetime
    reason: str | None = None


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    api_id: uuid.UUID
    application_id: uuid.UUID
    status: str
    valid_from: datetime
    valid_to: datetime
    reason: str | None


class PushApplicationCreate(BaseModel):
    source_datasource_id: uuid.UUID | None = None
    source_table: str
    target_application_id: uuid.UUID | None = None
    valid_from: datetime
    valid_to: datetime
    reason: str | None = None


class PushApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    applicant_id: uuid.UUID
    source_table: str
    target_application_id: uuid.UUID | None
    status: str
    valid_from: datetime
    valid_to: datetime
    reason: str | None


class PushTaskCreate(BaseModel):
    name: str
    schedule_cron: str | None = None


class PushTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    push_application_id: uuid.UUID
    name: str
    status: str
    schedule_cron: str | None


class PushDeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    push_task_id: uuid.UUID
    status: str
    rows: int
    target_system: str | None
    error: str | None
    created_at: datetime
