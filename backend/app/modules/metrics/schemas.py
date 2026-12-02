import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DimensionCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    source_table: str = Field(min_length=1, max_length=128)
    source_column: str = Field(min_length=1, max_length=128)
    type: str = "string"
    description: str | None = None


class DimensionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    source_table: str
    source_column: str
    type: str


class MetricCreate(BaseModel):
    code: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=128)
    type: str = "atomic"
    description: str | None = None
    formula: str | None = None
    sql_template: str = Field(min_length=1)
    source_tables: list[str] = Field(default_factory=list)
    owner: str | None = None
    dimensions: list[str] = Field(default_factory=list)


class DimensionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    source_table: str | None = Field(default=None, min_length=1, max_length=128)
    source_column: str | None = Field(default=None, min_length=1, max_length=128)
    type: str | None = None
    description: str | None = None


class MetricUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    type: str | None = None
    description: str | None = None
    formula: str | None = None
    sql_template: str | None = Field(default=None, min_length=1)
    source_tables: list[str] | None = None
    owner: str | None = None
    dimensions: list[str] | None = None
    changelog: str | None = None


class MetricCertificationUpdate(BaseModel):
    certification: Literal["draft", "certified", "deprecated"]


class MetricVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    metric_id: uuid.UUID
    version: int
    formula: str | None
    sql_template: str
    source_tables: list[str]
    changelog: str | None
    created_at: datetime


class MetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    type: str
    description: str | None
    formula: str | None
    sql_template: str
    source_tables: list[str]
    owner: str | None
    certification: str
    current_version: int
    status: str
    dimensions: list[DimensionRead]
    created_at: datetime


class MetricList(BaseModel):
    items: list[MetricRead]
    total: int


class MetricVersionCreate(BaseModel):
    formula: str | None = None
    sql_template: str = Field(min_length=1)
    source_tables: list[str] = Field(default_factory=list)
    changelog: str | None = None


class MetricQueryRequest(BaseModel):
    dimensions: list[str] = Field(default_factory=list)
    filters: dict[str, str] = Field(default_factory=dict)
    start: date
    end: date


class MetricQueryResponse(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    sql: str
