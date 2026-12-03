from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.modules.ingestion.sync_runner import SyncRunner
from app.modules.workflow.models import Workflow, WorkflowNode


@dataclass
class NodeResult:
    rows_read: int = 0
    rows_written: int = 0
    log: str = ""


@dataclass
class NodeContext:
    db: Session
    workflow: Workflow
    node: WorkflowNode
    params: dict[str, Any]
    variables: dict[str, Any]


class NodeExecutor(Protocol):
    def execute(self, context: NodeContext) -> NodeResult: ...


class SqlScriptExecutor:
    def execute(self, context: NodeContext) -> NodeResult:
        sql = context.node.config.get("sql")
        if not sql or not str(sql).strip():
            raise ApiError("invalid_node_config", "SQL 节点缺少 SQL", status_code=400)
        rendered = str(sql)
        for key, value in context.variables.items():
            rendered = rendered.replace(f"${{{key}}}", str(value))
        client = DorisClient(get_settings())
        rows = client.execute(rendered)
        return NodeResult(rows_read=len(rows), log=f"SQL 执行完成，返回 {len(rows)} 行")


class DataSyncExecutor:
    def execute(self, context: NodeContext) -> NodeResult:
        runner = SyncRunner(context.db, DorisClient(get_settings()))
        rows_read, rows_written = runner.run_config(context.node.config)
        return NodeResult(
            rows_read=rows_read,
            rows_written=rows_written,
            log=f"同步完成：读取 {rows_read} 行，写入 {rows_written} 行",
        )


class UnsupportedExecutor:
    def __init__(self, label: str) -> None:
        self.label = label

    def execute(self, context: NodeContext) -> NodeResult:
        raise ApiError(
            "executor_unavailable",
            f"{self.label}执行器尚未接入",
            status_code=400,
        )


def default_registry() -> dict[str, NodeExecutor]:
    return {
        "sql_script": SqlScriptExecutor(),
        "data_sync": DataSyncExecutor(),
        "quality_task": UnsupportedExecutor("质量任务"),
        "data_push": UnsupportedExecutor("数据推送"),
    }
