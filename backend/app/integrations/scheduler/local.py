from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.integrations.doris import DorisClient
from app.integrations.sql_guard import validate_etl
from app.modules.warehouse.models import SchedulerRun, SchedulerWorkflow


class LocalSchedulerAdapter:
    name = "local"

    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def publish(self, workflow: SchedulerWorkflow) -> str:
        return str(workflow.id)

    def trigger(self, workflow_id: str, params: dict) -> SchedulerRun:
        try:
            key = uuid.UUID(workflow_id)
        except ValueError as exc:
            raise ValueError(f"invalid workflow id: {workflow_id}") from exc
        workflow = self.db.get(SchedulerWorkflow, key)
        if workflow is None:
            raise ValueError(f"workflow not found: {workflow_id}")

        run = SchedulerRun(
            workflow_id=workflow.id,
            status="running",
            params=params,
            started_at=datetime.now(UTC),
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        try:
            sql = (workflow.definition or {}).get("sql")
            if not sql:
                raise ValueError("workflow has no SQL")
            validate_etl(sql)
            self.doris.execute(sql)
            run.status = "succeeded"
            run.external_run_id = f"local-{run.id}"
        except Exception as exc:
            run.status = "failed"
            run.error = str(exc)
        run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        return run
