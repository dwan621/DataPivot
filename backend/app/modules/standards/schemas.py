import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class NormCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    owner: str | None = Field(default=None, max_length=128)


class NormRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    description: str | None
    owner: str | None
    status: str
    created_at: datetime


class NormLinkCreate(BaseModel):
    link_type: Literal["norm", "data_element", "code_table", "word_root"]
    target_id: str


class NormLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    norm_id: uuid.UUID
    link_type: str
    target_id: str


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    parent_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=512)
    sort_order: int = 0


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    code: str
    parent_id: uuid.UUID | None
    description: str | None = None
    sort_order: int
    created_at: datetime
    children: list["CategoryRead"] = Field(default_factory=list)


CategoryRead.model_rebuild()


class ElementCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    element_type: Literal["basic", "metric"] = "basic"
    category_id: uuid.UUID | None = None
    data_type: str = Field(default="string", max_length=64)
    length: int | None = None
    precision: int | None = None
    nullable: bool = True
    default_value: str | None = None
    description: str | None = Field(default=None, max_length=512)
    code_table_id: uuid.UUID | None = None
    owner: str | None = None


class ElementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    element_type: str
    category_id: uuid.UUID | None
    data_type: str
    length: int | None
    precision: int | None
    nullable: bool
    default_value: str | None
    description: str | None
    code_table_id: uuid.UUID | None
    owner: str | None
    status: str
    created_at: datetime


class CodeTableCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    category_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=512)


class CodeTableRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    name: str
    category_id: uuid.UUID | None
    description: str | None
    status: str
    created_at: datetime


class CodeItemCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    sort_order: int = 0


class CodeItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code_table_id: uuid.UUID
    code: str
    name: str
    description: str | None
    sort_order: int


class WordRootCreate(BaseModel):
    english_abbr: str = Field(min_length=1, max_length=64)
    english_full: str = Field(min_length=1, max_length=128)
    chinese_names: list[str] = Field(default_factory=list)
    category_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=512)


class WordRootRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    english_abbr: str
    english_full: str
    chinese_names: list[str]
    category_id: uuid.UUID | None
    description: str | None
    created_at: datetime


class WordSuggestion(BaseModel):
    english_abbr: str
    english_full: str
    chinese_names: list[str]
