import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DataPolicyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    subject_type: Literal["role", "user", "*"] = "role"
    subject: str = Field(min_length=1, max_length=64)
    table_name: str = Field(min_length=1, max_length=128)
    column_name: str | None = Field(default=None, max_length=128)
    effect: Literal["allow", "deny"] = "allow"
    mask_type: Literal["full", "partial", "hash"] | None = None
    enabled: bool = True
    description: str | None = Field(default=None, max_length=512)


class DataPolicyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    subject_type: Literal["role", "user", "*"] | None = None
    subject: str | None = Field(default=None, min_length=1, max_length=64)
    table_name: str | None = Field(default=None, min_length=1, max_length=128)
    column_name: str | None = Field(default=None, max_length=128)
    effect: Literal["allow", "deny"] | None = None
    mask_type: Literal["full", "partial", "hash"] | None = None
    enabled: bool | None = None
    description: str | None = Field(default=None, max_length=512)


class DataPolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    subject_type: str
    subject: str
    table_name: str
    column_name: str | None
    effect: str
    mask_type: str | None
    enabled: bool
    description: str | None
    created_at: datetime
