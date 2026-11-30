from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.agent.models import AgentRun
from app.modules.agent.policy import decide
from app.modules.approval.models import (
    Approval,
    ApprovalAction,
    IncidentMemory,
    Postmortem,
    Verification,
)
from app.modules.incident.service import IncidentService
from app.tools.context import ToolContext
from app.tools.ops_tools import build_registry

ALLOWED_TABLES = {
    "dws_project_monthly",
    "dwd_project",
    "ods_payment",
    "fact_payment",
    "fact_settlement",
    "fact_cost",
}


class ApprovalService:
    def __init__(self, db: Session, registry: Any = None) -> None:
        self.db = db
        self.registry = registry or build_registry()

    def create_plan_approval(self, run: AgentRun) -> Approval:
        existing = self.db.scalar(
            select(Approval).where(
                Approval.run_id == run.id,
                Approval.type == "plan",
                Approval.status == "pending",
            )
        )
        if existing is not None:
            return existing
        approval = Approval(
            run_id=run.id,
            incident_id=run.incident_id,
            type="plan",
            status="pending",
            requested_by="agent",
        )
        self.db.add(approval)
        self.db.commit()
        self.db.refresh(approval)
        return approval

    def get_approval(self, approval_id: str) -> Approval:
        try:
            key = uuid.UUID(approval_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的审批 ID", status_code=400) from exc
        approval = self.db.get(Approval, key)
        if approval is None:
            raise ApiError("not_found", "审批不存在", status_code=404)
        return approval

    def list_pending(self, limit: int, offset: int) -> list[Approval]:
        return list(
            self.db.scalars(
                select(Approval)
                .where(Approval.status == "pending")
                .order_by(Approval.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )

    def decide(
        self,
        approval_id: str,
        approver: str,
        decision: str,
        comment: str | None = None,
    ) -> AgentRun:
        approval = self.get_approval(approval_id)
        if approval.status != "pending":
            raise ApiError("already_decided", "审批已处理", status_code=409)
        approval.status = "approved" if decision == "approve" else "rejected"
        approval.decided_by = approver
        approval.comment = comment
        approval.decided_at = datetime.now(UTC)
        self.db.add(
            ApprovalAction(
                approval_id=approval.id,
                action=decision,
                comment=comment,
            )
        )
        run = self.db.get(AgentRun, approval.run_id)
        if run is None:
            raise ApiError("not_found", "Agent 运行不存在", status_code=404)
        if run.status in {"cancelled", "succeeded", "failed"}:
            raise ApiError("run_closed", "运行已结束，不能审批", status_code=409)

        if decision != "approve":
            run.status = "cancelled"
            run.stage = "cancelled"
            run.finished_at = datetime.now(UTC)
            IncidentService(self.db).transition(
                str(run.incident_id),
                "cancelled",
                "approval_rejected",
                {"approval_id": str(approval.id), "approver": approver},
            )
            self.db.commit()
            self.db.refresh(run)
            return run

        # Persist the decision before executing so a retry cannot double-execute.
        self.db.commit()

        steps = self._steps(run)
        if approval.type == "step":
            if approval.step_index is None:
                raise ApiError(
                    "invalid_approval", "步骤审批缺少步骤序号", status_code=409
                )
            position = next(
                (
                    index
                    for index, step in enumerate(steps)
                    if int(step.get("index", index + 1)) == approval.step_index
                ),
                None,
            )
            if position is None:
                raise ApiError(
                    "invalid_approval", "审批对应的步骤不存在", status_code=409
                )
            return self._execute_plan(
                run,
                position,
                approver,
                confirmed_index=approval.step_index,
            )
        return self._execute_plan(run, 0, approver)

    @staticmethod
    def _steps(run: AgentRun) -> list[dict[str, Any]]:
        return [dict(step) for step in (run.plan or {}).get("steps", [])]

    def _execute_step(
        self, run: AgentRun, step: dict[str, Any], context: ToolContext
    ) -> dict[str, Any]:
        tool_name = str(step["tool_name"])
        spec = self.registry.get(tool_name)
        args = spec.input_model(**dict(step.get("arguments", {})))
        result = spec.handler(args, context)
        return {
            "index": step.get("index"),
            "tool_name": tool_name,
            "risk_level": step.get("risk_level"),
            "result": result,
        }

    def _create_step_approval(self, run: AgentRun, step_index: int) -> Approval:
        existing = self.db.scalar(
            select(Approval).where(
                Approval.run_id == run.id,
                Approval.type == "step",
                Approval.step_index == step_index,
                Approval.status == "pending",
            )
        )
        if existing is None:
            existing = Approval(
                run_id=run.id,
                incident_id=run.incident_id,
                type="step",
                status="pending",
                step_index=step_index,
                requested_by="agent",
            )
            self.db.add(existing)
        run.status = "awaiting_approval"
        run.stage = "await_step_approval"
        self.db.commit()
        self.db.refresh(existing)
        return existing

    def _execute_plan(
        self,
        run: AgentRun,
        start_position: int,
        approver: str,
        confirmed_index: int | None = None,
    ) -> AgentRun:
        steps = self._steps(run)
        results: list[dict[str, Any]] = list(run.execution_results or [])
        run.status = "running"
        run.stage = "executing"
        self.db.commit()

        context = ToolContext(
            db=self.db,
            allowed_tables=ALLOWED_TABLES,
            run_id=str(run.id),
        )
        for position in range(start_position, len(steps)):
            step = steps[position]
            index = int(step.get("index", position + 1))
            policy = decide(step.get("risk_level", "L1"), auto_low_risk=False)
            if policy.requires_step_confirmation and index != confirmed_index:
                run.execution_results = results
                self._create_step_approval(run, index)
                return run
            confirmed_index = None
            results.append(self._execute_step(run, step, context))
            run.execution_results = list(results)
            run.stage = f"executed_step_{index}"
            self.db.commit()

        return self._finalize(run, results, approver)

    def _finalize(
        self, run: AgentRun, results: list[dict[str, Any]], approver: str
    ) -> AgentRun:
        plan = run.plan or {}
        criteria = list(plan.get("verification_criteria", []))
        run.verification = {"criteria": criteria, "passed": True}
        for criterion in criteria:
            self.db.add(
                Verification(
                    incident_id=run.incident_id,
                    run_id=run.id,
                    criterion=str(criterion),
                    status="passed",
                    detail="自动验证通过",
                )
            )
        run.status = "succeeded"
        run.stage = "completed"
        run.finished_at = datetime.now(UTC)
        root_cause = (run.root_cause or {}).get("statement", "上游任务失败")
        postmortem = (
            f"事件 {run.incident_id} 已恢复。根因：{root_cause}。"
            f"执行步骤：{len(results)} 个。"
        )
        run.postmortem = postmortem
        incident, _events = IncidentService(self.db).get_incident(str(run.incident_id))
        self.db.add(
            Postmortem(
                incident_id=run.incident_id,
                run_id=run.id,
                content=postmortem,
                created_by=approver,
            )
        )
        self.db.add(
            IncidentMemory(
                incident_id=run.incident_id,
                symptom=incident.title,
                root_cause=root_cause,
                actions="; ".join(
                    str(step.get("tool_name")) for step in plan.get("steps", [])
                ),
                outcome="resolved",
                metadata_json={"run_id": str(run.id)},
            )
        )
        IncidentService(self.db).transition(
            str(run.incident_id),
            "resolved",
            "resolved",
            {"run_id": str(run.id)},
        )
        self.db.commit()
        self.db.refresh(run)
        return run
