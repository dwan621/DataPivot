import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PackageCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=512)
    sort_order: int = 0


class PackageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    code: str | None = Field(default=None, min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    description: str | None = None
    sort_order: int | None = None


class PackageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    parent_id: uuid.UUID | None
    description: str | None
    sort_order: int
    created_at: datetime
    children: list["PackageRead"] = Field(default_factory=list)


PackageRead.model_rebuild()


class MetamodelCreate(BaseModel):
    package_id: uuid.UUID
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    is_abstract: bool = False
    show_children: bool = True
    is_hanging: bool = False
    icon: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=512)


class MetamodelUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=128)
    is_abstract: bool | None = None
    show_children: bool | None = None
    is_hanging: bool | None = None
    icon: str | None = None
    description: str | None = None


class MetamodelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    package_id: uuid.UUID
    code: str
    name: str
    is_abstract: bool
    show_children: bool
    is_hanging: bool
    icon: str | None
    description: str | None
    created_at: datetime


class RelationCreate(BaseModel):
    relation_type: Literal["inheritance", "composition", "dependency"]
    target_metamodel_id: uuid.UUID
    description: str | None = Field(default=None, max_length=512)


class RelationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    metamodel_id: uuid.UUID
    relation_type: str
    target_metamodel_id: uuid.UUID
    description: str | None
