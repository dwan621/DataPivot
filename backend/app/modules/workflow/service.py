from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import User
from app.modules.workflow.dag import topological_order, validate_dag
from app.modules.workflow.executors import NodeContext, NodeExecutor
from app.modules.workflow.models import (
    Workflow,
    WorkflowEdge,
    WorkflowNode,
    WorkflowNodeRun,
    WorkflowRun,
)
from app.modules.workflow.schemas import (
    EdgeInput,
    NodeInput,
    WorkflowCreate,
    WorkflowUpdate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class WorkflowService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_workflows(self, limit: int, offset: int) -> tuple[list[Workflow], int]:
        total = int(self.db.scalar(select(func.count()).select_from(Workflow)) or 0)
        items = list(
            self.db.scalars(
                select(Workflow)
                .order_by(Workflow.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def get_workflow(self, workflow_id: str) -> Workflow:
        workflow = self.db.get(Workflow, _uuid(workflow_id, "工作流"))
        if workflow is None:
            raise ApiError("not_found", "工作流不存在", status_code=404)
        return workflow

    def create_workflow(self, payload: WorkflowCreate) -> Workflow:
        if self.db.scalar(select(Workflow).where(Workflow.code == payload.code)):
            raise ApiError("conflict", "工作流编码已存在", status_code=409)
        workflow = Workflow(
            name=payload.name,
            code=payload.code,
            type=payload.type,
            business_domain_id=payload.business_domain_id,
            description=payload.description,
            global_vars=payload.global_vars,
            owner=payload.owner,
            department_id=payload.department_id,
            status="draft",
        )
        self._replace_definition(workflow, payload.nodes, payload.edges)
        self.db.add(workflow)
        self.db.commit()
        self.db.refresh(workflow)
        return workflow

    def update_workflow(self, workflow_id: str, payload: WorkflowUpdate) -> Workflow:
        workflow = self.get_workflow(workflow_id)
        updates = payload.model_dump(exclude_unset=True, exclude={"nodes", "edges"})
        for key, value in updates.items():
            setattr(workflow, key, value)
        if payload.nodes is not None or payload.edges is not None:
            self._replace_definition(
                workflow, payload.nodes or [], payload.edges or []
            )
        self.db.commit()
        self.db.refresh(workflow)
        return workflow

    def delete_workflow(self, workflow_id: str) -> None:
        workflow = self.get_workflow(workflow_id)
        self.db.delete(workflow)
        self.db.commit()

    def set_status(self, workflow_id: str, status: str) -> Workflow:
        workflow = self.get_workflow(workflow_id)
        workflow.status = status
        self.db.commit()
        self.db.refresh(workflow)
        return workflow

    def validate(self, workflow: Workflow) -> list[str]:
        node_keys = [node.node_key for node in workflow.nodes]
        edges = [
            (edge.source_node_key, edge.target_node_key) for edge in workflow.edges
        ]
        validate_dag(node_keys, edges)
        return topological_order(node_keys, edges)

    def run(
        self,
        workflow: Workflow,
        params: dict[str, object],
        registry: dict[str, NodeExecutor],
        actor: User | None,
    ) -> WorkflowRun:
        order = self.validate(workflow)
        started = datetime.now(UTC)
        run = WorkflowRun(
            workflow_id=workflow.id,
            run_type="immediate",
            status="running",
            params=params,
            started_at=started,
            triggered_by=actor.id if actor is not None else None,
            department_id=workflow.department_id,
        )
        self.db.add(run)
        self.db.flush()

        nodes = {node.node_key: node for node in workflow.nodes}
        variables = {**workflow.global_vars, **params}
        failed = False
        for node_key in order:
            node = nodes[node_key]
            node_run = WorkflowNodeRun(
                workflow_run_id=run.id,
                node_key=node_key,
                status="running",
                started_at=datetime.now(UTC),
            )
            self.db.add(node_run)
            self.db.flush()
            executor = registry.get(node.node_type)
            try:
                if executor is None:
                    raise ApiError(
                        "executor_unavailable",
                        f"未注册节点执行器: {node.node_type}",
                        status_code=400,
                    )
                result = executor.execute(
                    NodeContext(
                        db=self.db,
                        workflow=workflow,
                        node=node,
                        params=params,
                        variables=variables,
                    )
                )
                node_run.status = "success"
                node_run.rows_read = result.rows_read
                node_run.rows_written = result.rows_written
                node_run.log = result.log
            except Exception as exc:  # noqa: BLE001 - execution boundary
                node_run.status = "failed"
                node_run.error = str(exc)
                run.status = "failed"
                run.error = str(exc)
                failed = True
            node_run.finished_at = datetime.now(UTC)
            if failed:
                break

        if not failed:
            run.status = "success"
        run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        return run

    def list_runs(
        self, workflow_id: str, limit: int, offset: int
    ) -> tuple[list[WorkflowRun], int]:
        workflow = self.get_workflow(workflow_id)
        base = select(WorkflowRun).where(WorkflowRun.workflow_id == workflow.id)
        count = (
            select(func.count())
            .select_from(WorkflowRun)
            .where(WorkflowRun.workflow_id == workflow.id)
        )
        total = int(self.db.scalar(count) or 0)
        items = list(
            self.db.scalars(
                base.order_by(WorkflowRun.created_at.desc()).offset(offset).limit(limit)
            )
        )
        return items, total

    def get_run(self, run_id: str) -> WorkflowRun:
        run = self.db.get(WorkflowRun, _uuid(run_id, "工作流运行"))
        if run is None:
            raise ApiError("not_found", "工作流运行不存在", status_code=404)
        return run

    def _replace_definition(
        self,
        workflow: Workflow,
        nodes: list[NodeInput],
        edges: list[EdgeInput],
    ) -> None:
        node_keys = [node.node_key for node in nodes]
        edge_pairs = [
            (edge.source_node_key, edge.target_node_key) for edge in edges
        ]
        validate_dag(node_keys, edge_pairs)
        # 先删除旧定义并 flush，避免同一次事务中先 INSERT 后 DELETE 触发
        # (workflow_id, node_key) / (workflow_id, source, target) 唯一约束。
        if workflow.nodes or workflow.edges:
            workflow.nodes.clear()
            workflow.edges.clear()
            self.db.flush()
        workflow.nodes = [
            WorkflowNode(
                node_key=node.node_key,
                node_type=node.node_type,
                name=node.name,
                config=node.config,
                position_x=node.position_x,
                position_y=node.position_y,
                sort_order=node.sort_order or index,
            )
            for index, node in enumerate(nodes)
        ]
        workflow.edges = [
            WorkflowEdge(
                source_node_key=edge.source_node_key,
                target_node_key=edge.target_node_key,
            )
            for edge in edges
        ]
