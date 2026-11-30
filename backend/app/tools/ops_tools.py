from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.integrations.sql_guard import validate_readonly
from app.tools.context import ToolContext
from app.tools.registry import ToolRegistry, ToolSpec


class GetIncidentInput(BaseModel):
    incident_id: str


class SearchMetadataInput(BaseModel):
    query: str = Field(min_length=1)


class RunReadonlySqlInput(BaseModel):
    sql: str
    limit: int = Field(default=200, ge=1, le=1000)


class RerunJobInput(BaseModel):
    workflow_id: str


class RefreshMetricInput(BaseModel):
    metric_code: str


class RebuildPartitionInput(BaseModel):
    table_name: str
    partition: str


class NotifyOwnerInput(BaseModel):
    incident_id: str
    message: str


def _get_incident(args: BaseModel, context: ToolContext) -> dict[str, Any]:
    from app.modules.incident.service import IncidentService

    assert isinstance(args, GetIncidentInput)
    incident, events = IncidentService(context.db).get_incident(args.incident_id)
    return {
        "id": str(incident.id),
        "code": incident.code,
        "status": incident.status,
        "events": len(events),
    }


def _search_metadata(args: BaseModel, context: ToolContext) -> dict[str, Any]:
    from app.modules.catalog.service import CatalogService

    assert isinstance(args, SearchMetadataInput)
    tables = CatalogService(context.db).search(args.query, 10)
    return {
        "items": [{"table_name": table.table_name, "layer": table.layer} for table in tables],
        "query": args.query,
    }


def _run_readonly_sql(args: BaseModel, context: ToolContext) -> dict[str, Any]:
    assert isinstance(args, RunReadonlySqlInput)
    guarded = validate_readonly(args.sql, context.allowed_tables)
    rows: list[dict[str, Any]] = []
    if context.doris is not None:
        rows = context.doris.execute(guarded)[: args.limit]
    return {
        "guarded_sql": guarded,
        "rows": rows,
        "truncated": len(rows) >= args.limit,
    }


def _queued(name: str, args: BaseModel) -> dict[str, Any]:
    return {"status": "queued", "tool": name, "arguments": args.model_dump()}


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            "get_incident",
            "获取事件详情与时间线",
            "L0",
            GetIncidentInput,
            _get_incident,
        )
    )
    registry.register(
        ToolSpec(
            "search_metadata",
            "检索表/字段资产",
            "L0",
            SearchMetadataInput,
            _search_metadata,
        )
    )
    registry.register(
        ToolSpec(
            "run_readonly_sql",
            "受控只读 SQL 查询",
            "L0",
            RunReadonlySqlInput,
            _run_readonly_sql,
        )
    )
    registry.register(
        ToolSpec(
            "rerun_job",
            "重跑失败任务",
            "L1",
            RerunJobInput,
            lambda args, context: _queued("rerun_job", args),
        )
    )
    registry.register(
        ToolSpec(
            "refresh_metric",
            "刷新指标",
            "L1",
            RefreshMetricInput,
            lambda args, context: _queued("refresh_metric", args),
        )
    )
    registry.register(
        ToolSpec(
            "notify_owner",
            "通知负责人",
            "L1",
            NotifyOwnerInput,
            lambda args, context: _queued("notify_owner", args),
        )
    )
    registry.register(
        ToolSpec(
            "rebuild_partition",
            "重建分区",
            "L2",
            RebuildPartitionInput,
            lambda args, context: _queued("rebuild_partition", args),
        )
    )
    return registry
