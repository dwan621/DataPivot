import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FolderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    folder_type: str = "script"
    parent_id: uuid.UUID | None = None
    description: str | None = None


class FolderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    folder_type: str
    parent_id: uuid.UUID | None
    description: str | None


class FileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    folder_id: uuid.UUID | None = None
    file_type: str = "script"
    content: str | None = None
    description: str | None = None


class FileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    file_type: str
    folder_id: uuid.UUID | None
    content: str | None
    description: str | None


class UdfCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    class_name: str = Field(min_length=1, max_length=255)
    folder_id: uuid.UUID | None = None
    jar_file_id: uuid.UUID | None = None
    description: str | None = None


class UdfRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    class_name: str
    folder_id: uuid.UUID | None
    jar_file_id: uuid.UUID | None
    description: str | None
    status: str


class ExploreRequest(BaseModel):
    sql: str = Field(min_length=1)


class ExploreRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    sql: str
    status: str
    rows: int
    elapsed_ms: int
    error: str | None
    created_at: datetime


class ExploreResult(BaseModel):
    columns: list[str]
    rows: list[list[Any]]
    elapsed_ms: int
    run_id: uuid.UUID


class RealtimeDevCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    table_name: str = Field(min_length=1, max_length=128)
    description: str | None = None
