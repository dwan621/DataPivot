from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

WorkflowType = Literal[
    "offline_sync",
    "realtime_sync",
    "offline_dev",
    "realtime_dev",
    "push",
    "quality",
]
NodeType = Literal["data_sync", "sql_script", "quality_task", "data_push"]


class NodeInput(BaseModel):
    node_key: str = Field(min_length=1, max_length=64)
    node_type: NodeType
    name: str = Field(min_length=1, max_length=128)
    config: dict[str, Any] = Field(default_factory=dict)
    position_x: float = 0
    position_y: float = 0
    sort_order: int = 0


class EdgeInput(BaseModel):
    source_node_key: str = Field(min_length=1, max_length=64)
    target_node_key: str = Field(min_length=1, max_length=64)


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=1, max_length=64)
    type: WorkflowType
    business_domain_id: uuid.UUID | None = None
    description: str | None = Field(default=None, max_length=512)
    global_vars: dict[str, Any] = Field(default_factory=dict)
    owner: str | None = Field(default=None, max_length=128)
    department_id: uuid.UUID | None = None
    nodes: list[NodeInput] = Field(default_factory=list)
    edges: list[EdgeInput] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=512)
    global_vars: dict[str, Any] | None = None
    owner: str | None = Field(default=None, max_length=128)
    nodes: list[NodeInput] | None = None
    edges: list[EdgeInput] | None = None


class WorkflowStatusUpdate(BaseModel):
    status: Literal["draft", "enabled", "disabling", "disabled", "enabling"]


class NodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    node_key: str
    node_type: str
    name: str
    config: dict[str, Any]
    position_x: float
    position_y: float
    sort_order: int


class EdgeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source_node_key: str
    target_node_key: str


class WorkflowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    code: str
    type: str
    business_domain_id: uuid.UUID | None
    description: str | None
    global_vars: dict[str, Any]
    status: str
    owner: str | None
    department_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    nodes: list[NodeRead] = Field(default_factory=list)
    edges: list[EdgeRead] = Field(default_factory=list)


class WorkflowList(BaseModel):
    items: list[WorkflowRead]
    total: int


class ValidateResponse(BaseModel):
    valid: bool
    order: list[str] = Field(default_factory=list)


class RunRequest(BaseModel):
    params: dict[str, Any] = Field(default_factory=dict)


class NodeRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    node_key: str
    status: str
    rows_read: int
    rows_written: int
    started_at: datetime | None
    finished_at: datetime | None
    log: str | None
    error: str | None


class WorkflowRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workflow_id: uuid.UUID
    run_type: str
    status: str
    params: dict[str, Any]
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None
    created_at: datetime
    node_runs: list[NodeRunRead] = Field(default_factory=list)


class WorkflowRunList(BaseModel):
    items: list[WorkflowRunRead]
    total: int
