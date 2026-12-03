import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class DataSourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    type: Literal["mysql", "postgresql", "oracle", "sqlserver"] = "mysql"
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=3306, ge=1, le=65535)
    database: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)
    options: dict[str, Any] = Field(default_factory=dict)


class DataSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    type: Literal["mysql", "postgresql", "oracle", "sqlserver"] | None = None
    host: str | None = Field(default=None, min_length=1, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    database: str | None = Field(default=None, min_length=1, max_length=128)
    username: str | None = Field(default=None, min_length=1, max_length=128)
    password: str | None = Field(default=None, min_length=1, max_length=256)
    options: dict[str, Any] | None = None
    status: str | None = Field(default=None, max_length=32)


class DataSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: str
    host: str
    port: int
    database: str
    username: str
    status: str
    created_at: datetime


class SyncRequest(BaseModel):
    datasource_id: str


class SyncResult(BaseModel):
    tables: int
    columns: int


class ColumnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    column_name: str
    data_type: str
    nullable: bool
    is_sensitive: bool
    ordinal: int


class TableRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    table_name: str
    database_name: str
    layer: str
    description: str | None
    owner: str | None
    tags: list[str]
    row_count: int
    last_loaded_at: datetime | None


class TableDetail(TableRead):
    columns: list[ColumnRead]


class TableList(BaseModel):
    items: list[TableRead]
    total: int


class TableUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=512)
    owner: str | None = Field(default=None, max_length=128)
    tags: list[str] | None = None
