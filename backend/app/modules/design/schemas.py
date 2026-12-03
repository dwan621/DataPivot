import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class LayerCreate(BaseModel):
    level: int
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=64)
    custom_attributes: list[dict[str, Any]] = Field(default_factory=list)
    locked: bool = False


class LayerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    level: int
    code: str
    name: str
    custom_attributes: list[dict[str, Any]]
    locked: bool


class ThemeDomainCreate(BaseModel):
    parent_id: uuid.UUID | None = None
    layer_id: uuid.UUID
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=512)
    attributes: dict[str, Any] = Field(default_factory=dict)


class ThemeDomainRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    parent_id: uuid.UUID | None
    layer_id: uuid.UUID
    name: str
    code: str
    description: str | None
    attributes: dict[str, Any]
    children: list["ThemeDomainRead"] = Field(default_factory=list)


ThemeDomainRead.model_rebuild()


class TableLayerCreate(BaseModel):
    code: str = Field(min_length=1, max_length=16)
    name: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=512)
    sort_order: int = 0
    data_lake_id: uuid.UUID | None = None


class TableLayerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    sort_order: int
    data_lake_id: uuid.UUID | None
    locked: bool


class ModelCreate(BaseModel):
    model_type: Literal["logical", "physical"]
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=512)
    owner: str | None = Field(default=None, max_length=128)
    layer_id: uuid.UUID | None = None
    data_lake_id: uuid.UUID | None = None
    table_name: str | None = Field(default=None, max_length=128)
    attributes: list[dict[str, Any]] = Field(default_factory=list)
    indexes: list[dict[str, Any]] = Field(default_factory=list)
    relations: list[dict[str, Any]] = Field(default_factory=list)
    version: str = "v1"


class ModelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    owner: str | None = None
    layer_id: uuid.UUID | None = None
    data_lake_id: uuid.UUID | None = None
    table_name: str | None = None
    attributes: list[dict[str, Any]] | None = None
    indexes: list[dict[str, Any]] | None = None
    relations: list[dict[str, Any]] | None = None
    version: str | None = None


class ModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    model_type: str
    name: str
    code: str
    source_model_id: uuid.UUID | None
    layer_id: uuid.UUID | None
    data_lake_id: uuid.UUID | None
    table_name: str | None
    description: str | None
    owner: str | None
    status: str
    version: str
    attributes: list[dict[str, Any]]
    indexes: list[dict[str, Any]]
    relations: list[dict[str, Any]]
    ddl: str | None
    created_at: datetime
    updated_at: datetime


class InstantiateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    table_name: str = Field(min_length=1, max_length=128)
    layer_id: uuid.UUID | None = None
    data_lake_id: uuid.UUID | None = None
    version: str = "v1"
    ddl: str | None = None


class ExecuteResult(BaseModel):
    table_name: str
    ddl: str
    registered: bool
