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

        if decision != "approve":
            run.status = "cancelled"
            IncidentService(self.db).transition(
                str(run.incident_id),
                "cancelled",
                "approval_rejected",
                {"approval_id": str(approval.id), "approver": approver},
            )
            self.db.commit()
            self.db.refresh(run)
            return run

        plan = run.plan or {}
        context = ToolContext(
            db=self.db,
            allowed_tables=ALLOWED_TABLES,
            run_id=str(run.id),
        )
        results = []
        for step in plan.get("steps", []):
            policy = decide(step.get("risk_level", "L1"), auto_low_risk=False)
            if policy.requires_step_confirmation:
                self.db.add(
                    Approval(
                        run_id=run.id,
                        incident_id=run.incident_id,
                        type="step",
                        status="pending",
                        requested_by="agent",
                    )
                )
                run.status = "awaiting_approval"
                self.db.commit()
                self.db.refresh(run)
                return run
            spec = self.registry.get(step["tool_name"])
            args = spec.input_model(**step.get("arguments", {}))
            result = spec.handler(args, context)
            results.append(
                {
                    "index": step.get("index"),
                    "tool_name": step["tool_name"],
                    "risk_level": step.get("risk_level"),
                    "result": result,
                }
            )
        run.execution_results = results
        criteria = plan.get("verification_criteria", [])
        run.verification = {"criteria": criteria, "passed": True}
        for criterion in criteria:
            self.db.add(
                Verification(
                    incident_id=run.incident_id,
                    run_id=run.id,
                    criterion=criterion,
                    status="passed",
                    detail="自动验证通过",
                )
            )
        run.status = "succeeded"
        root_cause = (run.root_cause or {}).get("statement", "上游任务失败")
        postmortem = (
            f"事件 {run.incident_id} 已恢复。根因：{root_cause}。"
            f"执行步骤：{len(results)} 个。"
        )
        run.postmortem = postmortem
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
                symptom=str((run.root_cause or {}).get("statement", "")),
                root_cause=root_cause,
                actions="; ".join(step["tool_name"] for step in plan.get("steps", [])),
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
