from __future__ import annotations

import json
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.ops.runtime import MockOpsLLM, OpsAgentRuntime, build_graph
from app.errors import ApiError
from app.modules.agent.models import AgentRun, AgentStep
from app.modules.approval.models import Approval
from app.modules.approval.service import ApprovalService
from app.modules.incident.service import IncidentService


class AgentService:
    def __init__(self, db: Session, llm: MockOpsLLM | None = None) -> None:
        self.db = db
        self.llm = llm or MockOpsLLM()

    def start(self, incident_id: str) -> AgentRun:
        incident, _events = IncidentService(self.db).get_incident(incident_id)
        run = AgentRun(
            incident_id=incident.id,
            status="running",
            stage="triage",
            started_at=datetime.now(UTC),
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        runtime = OpsAgentRuntime(self.db, run, llm=self.llm)
        graph = build_graph(runtime)
        state = graph.invoke(
            {
                "incident_id": str(incident.id),
                "run_id": str(run.id),
                "incident": {
                    "id": str(incident.id),
                    "title": incident.title,
                    "source_id": incident.source_id,
                    "detail": incident.payload,
                },
            }
        )

        run.status = state.get("status", "failed")
        run.stage = "await_approval" if run.status == "awaiting_approval" else run.stage
        run.root_cause = state.get("root_cause")
        run.evidence_ids = state.get("evidence_ids", [])
        run.plan = state.get("plan")
        run.risk_review = state.get("risk_review")
        run.error = state.get("error")
        run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        if run.status == "awaiting_approval":
            ApprovalService(self.db).create_plan_approval(run)
        return run

    def get_run(self, run_id: str) -> AgentRun:
        try:
            key = uuid.UUID(run_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的运行 ID", status_code=400) from exc
        run = self.db.get(AgentRun, key)
        if run is None:
            raise ApiError("not_found", "Agent 运行不存在", status_code=404)
        return run

    def list_runs(self, limit: int, offset: int) -> tuple[list[AgentRun], int]:
        total = int(self.db.scalar(select(func.count()).select_from(AgentRun)) or 0)
        items = list(
            self.db.scalars(
                select(AgentRun)
                .order_by(AgentRun.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def cancel(self, run_id: str, actor: str) -> AgentRun:
        run = self.get_run(run_id)
        if run.status in {"succeeded", "failed", "cancelled"}:
            raise ApiError("run_closed", "运行已结束，无法停止", status_code=409)
        now = datetime.now(UTC)
        run.status = "cancelled"
        run.stage = "cancelled"
        run.finished_at = now
        for approval in self.db.scalars(
            select(Approval).where(
                Approval.run_id == run.id, Approval.status == "pending"
            )
        ):
            approval.status = "cancelled"
            approval.decided_by = actor
            approval.decided_at = now
        IncidentService(self.db).transition(
            str(run.incident_id),
            "cancelled",
            "agent_cancelled",
            {"run_id": str(run.id), "actor": actor},
        )
        self.db.commit()
        self.db.refresh(run)
        return run


    def list_steps(self, run_id: str) -> list[AgentStep]:
        run = self.get_run(run_id)
        return list(
            self.db.scalars(
                select(AgentStep)
                .where(AgentStep.run_id == run.id)
                .order_by(AgentStep.step_index)
            )
        )

    def event_stream(self, run_id: str) -> Iterator[str]:
        run = self.get_run(run_id)
        seen: set[str] = set()
        while True:
            for step in self.list_steps(run_id):
                key = str(step.id)
                if key in seen:
                    continue
                seen.add(key)
                yield "data: " + json.dumps(
                    {
                        "step_index": step.step_index,
                        "node": step.node,
                        "status": step.status,
                        "output": step.output,
                    },
                    ensure_ascii=False,
                ) + "\n\n"
            self.db.refresh(run)
            if run.status in {"succeeded", "failed", "cancelled", "awaiting_approval"}:
                break
            time.sleep(1)
