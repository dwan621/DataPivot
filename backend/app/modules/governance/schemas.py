import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class QualityRuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    table_name: str = Field(min_length=1, max_length=128)
    column_name: str | None = None
    rule_type: str
    config: dict[str, Any] = Field(default_factory=dict)
    threshold: float | None = None
    schedule_cron: str | None = None
    owner: str | None = None
    enabled: bool = True


class QualityRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    table_name: str
    column_name: str | None
    rule_type: str
    config: dict[str, Any]
    threshold: float | None
    schedule_cron: str | None
    owner: str | None
    enabled: bool
    created_at: datetime


class QualityResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule_id: uuid.UUID
    run_id: uuid.UUID
    stat_date: date
    passed: bool
    metric_value: float | None
    threshold: float | None
    sample: list[dict[str, Any]]
    created_at: datetime


class StandardDictCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    description: str | None = None


class QualityRuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    table_name: str | None = Field(default=None, min_length=1, max_length=128)
    column_name: str | None = None
    rule_type: str | None = None
    config: dict[str, Any] | None = None
    threshold: float | None = None
    schedule_cron: str | None = None
    owner: str | None = None
    enabled: bool | None = None


class StandardDictUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None


class StandardDictRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    description: str | None
