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


class QualityTaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    table_name: str = Field(min_length=1, max_length=128)
    schedule_cron: str | None = None
    owner: str | None = None
    department_id: uuid.UUID | None = None


class QualityTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    table_name: str
    status: str
    schedule_cron: str | None
    owner: str | None
    created_at: datetime


class QualityTaskRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    task_id: uuid.UUID
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    passed_rules: int
    failed_rules: int
    rows_checked: int
    error: str | None
    created_at: datetime


class QualityRuleResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    task_run_id: uuid.UUID
    rule_id: uuid.UUID
    passed: bool
    failed_rows: int
    total_rows: int
    sample: list[dict[str, Any]]
    error: str | None


class QualityIssueCreate(BaseModel):
    code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1024)
    department_id: uuid.UUID | None = None
    owner: str | None = None
    priority: str = "medium"
    primary_key: str | None = None
    task_id: uuid.UUID | None = None


class QualityIssueRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    code: str
    title: str
    description: str | None
    status: str
    department_id: uuid.UUID | None
    owner: str | None
    priority: str
    primary_key: str | None
    whitelist_status: str
    task_id: uuid.UUID | None
    created_at: datetime


class QualityIssueDataCreate(BaseModel):
    file_asset_id: uuid.UUID | None = None
    rows: int = 0
    mismatched_rows: int = 0


class QualityIssueDataRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    issue_id: uuid.UUID
    file_asset_id: uuid.UUID | None
    rows: int
    mismatched_rows: int
    status: str
    created_at: datetime


class WhitelistCreate(BaseModel):
    reason: str = Field(min_length=1, max_length=512)


class WhitelistRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    issue_id: uuid.UUID
    reason: str
    status: str
    created_at: datetime


class SpecialTaskCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=512)
    department_id: uuid.UUID | None = None
    owner: str | None = None


class SpecialTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    code: str
    description: str | None
    status: str
    department_id: uuid.UUID | None
    owner: str | None
    created_at: datetime


class WhitelistReview(BaseModel):
    approved: bool
