from __future__ import annotations

import threading
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session_factory
from app.errors import ApiError
from app.modules.workflow.executors import NodeContext, NodeExecutor
from app.modules.workflow.models import Workflow, WorkflowNodeRun, WorkflowRun


class RealtimeManager:
    def __init__(self) -> None:
        self._threads: dict[str, threading.Event] = {}
        self._runs: dict[str, tuple[str, str]] = {}

    def start(
        self,
        db: Session,
        workflow: Workflow,
        registry: dict[str, NodeExecutor],
    ) -> WorkflowRun:
        if workflow.type not in {"realtime_sync", "realtime_dev"}:
            raise ApiError("invalid_workflow", "不是实时任务", status_code=400)
        if workflow.status == "enabled":
            raise ApiError("already_running", "实时任务已在运行", status_code=409)
        if not workflow.nodes:
            raise ApiError("empty_workflow", "实时任务没有节点", status_code=400)

        run = WorkflowRun(
            workflow_id=workflow.id,
            run_type="realtime",
            status="running",
            params={},
            started_at=datetime.now(UTC),
        )
        db.add(run)
        db.flush()
        node = workflow.nodes[0]
        node_run = WorkflowNodeRun(
            workflow_run_id=run.id,
            node_key=node.node_key,
            status="running",
            started_at=datetime.now(UTC),
        )
        db.add(node_run)
        workflow.status = "enabled"
        db.commit()
        db.refresh(run)
        self._runs[str(workflow.id)] = (str(run.id), str(node_run.id))

        settings = get_settings()
        if settings.realtime_poller_enabled:
            stop = threading.Event()
            self._threads[str(workflow.id)] = stop
            thread = threading.Thread(
                target=self._loop,
                args=(
                    str(workflow.id),
                    str(run.id),
                    str(node_run.id),
                    registry,
                    stop,
                ),
                daemon=True,
            )
            thread.start()
        return run

    def tick(
        self,
        db: Session,
        workflow: Workflow,
        registry: dict[str, NodeExecutor],
    ) -> WorkflowNodeRun:
        ids = self._runs.get(str(workflow.id))
        if ids is None:
            raise ApiError("not_running", "实时任务未运行", status_code=400)
        run_id, node_run_id = ids
        run = db.get(WorkflowRun, run_id)
        node_run = db.get(WorkflowNodeRun, node_run_id)
        if run is None or node_run is None:
            raise ApiError("not_running", "实时任务实例不存在", status_code=400)
        node = workflow.nodes[0]
        executor = registry.get(node.node_type)
        if executor is None:
            raise ApiError("executor_unavailable", "未注册节点执行器", status_code=400)
        result = executor.execute(
            NodeContext(
                db=db,
                workflow=workflow,
                node=node,
                params={},
                variables={**workflow.global_vars},
            )
        )
        node_run.rows_read += result.rows_read
        node_run.rows_written += result.rows_written
        node_run.log = (node_run.log or "") + result.log + "\n"
        node_run.started_at = node_run.started_at or datetime.now(UTC)
        db.commit()
        db.refresh(node_run)
        return node_run

    def stop(self, db: Session, workflow: Workflow) -> Workflow:
        ids = self._runs.pop(str(workflow.id), None)
        stop = self._threads.pop(str(workflow.id), None)
        if stop is not None:
            stop.set()
        workflow.status = "disabled"
        if ids is not None:
            run = db.get(WorkflowRun, ids[0])
            node_run = db.get(WorkflowNodeRun, ids[1])
            now = datetime.now(UTC)
            if node_run is not None:
                node_run.status = "success"
                node_run.finished_at = now
            if run is not None:
                run.status = "success"
                run.finished_at = now
        db.commit()
        db.refresh(workflow)
        return workflow

    def status(self, db: Session, workflow: Workflow) -> dict[str, object]:
        ids = self._runs.get(str(workflow.id))
        run = None
        node_run = None
        if ids is not None:
            run = db.get(WorkflowRun, ids[0])
            node_run = db.get(WorkflowNodeRun, ids[1])
        if run is None:
            run = db.scalar(
                select(WorkflowRun)
                .where(
                    WorkflowRun.workflow_id == workflow.id,
                    WorkflowRun.run_type == "realtime",
                )
                .order_by(WorkflowRun.created_at.desc())
                .limit(1)
            )
            if run is not None and run.node_runs:
                node_run = run.node_runs[0]
        return {
            "workflow_id": str(workflow.id),
            "status": workflow.status,
            "run_id": str(run.id) if run is not None else None,
            "node_run_id": str(node_run.id) if node_run is not None else None,
            "rows_read": node_run.rows_read if node_run is not None else 0,
            "rows_written": node_run.rows_written if node_run is not None else 0,
        }

    def _loop(
        self,
        workflow_id: str,
        run_id: str,
        node_run_id: str,
        registry: dict[str, NodeExecutor],
        stop: threading.Event,
    ) -> None:
        interval = max(get_settings().realtime_interval_seconds, 1)
        while not stop.is_set():
            stop.wait(interval)
            if stop.is_set():
                break
            try:
                with get_session_factory()() as db:
                    workflow = db.get(Workflow, workflow_id)
                    if workflow is None:
                        break
                    self._runs[str(workflow.id)] = (run_id, node_run_id)
                    self.tick(db, workflow, registry)
            except Exception:  # noqa: BLE001 - poller boundary
                continue


realtime_manager = RealtimeManager()
