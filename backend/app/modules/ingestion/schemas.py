import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IngestionTaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    datasource_id: str
    source_table: str = Field(min_length=1, max_length=128)
    target_table: str = Field(min_length=1, max_length=128)
    mode: Literal["full", "incremental"] = "full"
    watermark_column: str | None = None
    mapping: dict[str, str] = Field(default_factory=dict)
    transform: dict[str, str] = Field(default_factory=dict)
    schedule_cron: str | None = None


class IngestionTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    source_table: str
    target_table: str
    mode: str
    watermark_column: str | None
    status: str
    created_at: datetime


class IngestionTaskList(BaseModel):
    items: list[IngestionTaskRead]
    total: int


class IngestionRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    rows_read: int
    rows_written: int
    error: str | None


class IngestionRunList(BaseModel):
    items: list[IngestionRunRead]
    total: int


class FileAssetRead(BaseModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    encoding: str | None
    schema_info: dict
    status: str
    uploaded_by: str | None


class FilePreview(BaseModel):
    items: list[dict]


class FileImportRequest(BaseModel):
    target_table: str = Field(min_length=1, max_length=128)
    mapping: dict[str, str] = Field(default_factory=dict)


class FileImportResponse(BaseModel):
    rows_written: int
    target_table: str


class BusinessDomainCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=512)


class BusinessDomainRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    description: str | None
    status: str
    created_at: datetime


class FileImportTaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    target_table: str = Field(min_length=1, max_length=128)
    file_id: uuid.UUID
    business_domain_id: uuid.UUID | None = None
    mapping: dict[str, str] = Field(default_factory=dict)


class FileImportTaskUpdateFile(BaseModel):
    file_id: uuid.UUID


class FileImportTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    target_table: str
    business_domain_id: uuid.UUID | None
    latest_file_id: uuid.UUID | None
    status: str
    created_at: datetime


class FileImportTaskList(BaseModel):
    items: list[FileImportTaskRead]
    total: int


class FileImportRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    file_asset_id: uuid.UUID | None
    version: int
    status: str
    rows_written: int
    error: str | None
    created_at: datetime


class FileImportRecordList(BaseModel):
    items: list[FileImportRecordRead]
    total: int
