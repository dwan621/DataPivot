import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

LayerName = Literal["ods", "dwd", "dws", "dwm", "app", "ads"]


class WarehouseModelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    layer: LayerName
    description: str | None = None
    columns: list[dict[str, Any]]
    partition_column: str = "stat_month"
    bucket_count: int = Field(default=4, ge=1, le=64)
    owner: str | None = None


class WarehouseModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    layer: str
    description: str | None
    columns: list[dict[str, Any]]
    partition_column: str
    bucket_count: int
    status: str
    owner: str | None = None
    created_at: datetime


class WarehouseModelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    layer: LayerName | None = None
    description: str | None = None
    columns: list[dict[str, Any]] | None = None
    partition_column: str | None = None
    bucket_count: int | None = Field(default=None, ge=1, le=64)
    owner: str | None = None


class SqlPreviewRequest(BaseModel):
    sql: str = Field(min_length=1)
    limit: int = Field(default=100, ge=1, le=500)


class QueryResult(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    sql: str


class WarehouseModelList(BaseModel):
    items: list[WarehouseModelRead]
    total: int


class EtlTaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    target_table: str = Field(min_length=1, max_length=128)
    sql: str = Field(min_length=1)
    dependencies: list[str] = Field(default_factory=list)
    schedule_cron: str | None = None


class EtlTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    target_table: str
    sql: str
    dependencies: list[str]
    schedule_cron: str | None
    status: str
    scheduler_workflow_id: uuid.UUID | None
    created_at: datetime


class EtlTaskList(BaseModel):
    items: list[EtlTaskRead]
    total: int


class DdlResponse(BaseModel):
    ddl: str


class SchedulerWorkflowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: str
    adapter: str
    external_id: str | None
    status: str


class SchedulerRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None


class SchedulerRunList(BaseModel):
    items: list[SchedulerRunRead]
    total: int
