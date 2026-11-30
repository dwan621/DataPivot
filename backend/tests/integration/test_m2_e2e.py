import pytest
from sqlalchemy import select

from app.agents.ops.runtime import MockOpsLLM
from app.errors import ApiError
from app.modules.agent.service import AgentService
from app.modules.approval.models import Approval, IncidentMemory
from app.modules.approval.service import ApprovalService
from app.modules.incident.fault_injection import FaultInjectionService
from app.modules.incident.models import Evidence

SCENARIOS = ["job_failed", "quality_failed", "freshness_breach", "metric_anomaly"]


class L2MockLLM(MockOpsLLM):
    def plan(self, state):
        plan = super().plan(state)
        plan["steps"] = [
            {
                "index": 1,
                "description": "通知事件负责人",
                "tool_name": "notify_owner",
                "arguments": {
                    "incident_id": state.get("incident_id"),
                    "message": "L2 操作前置通知",
                },
                "risk_level": "L1",
                "expected_duration_s": 5,
                "rollback": "无需回滚",
                "verification": "通知已发送",
                "requires_confirm": False,
            },
            {
                "index": 2,
                "description": "重建分区",
                "tool_name": "rebuild_partition",
                "arguments": {
                    "table_name": "dws_project_monthly",
                    "partition": "202611",
                },
                "risk_level": "L2",
                "expected_duration_s": 300,
                "rollback": "从备份恢复分区",
                "verification": "分区数据可查询",
                "requires_confirm": True,
            },
        ]
        return plan



@pytest.mark.parametrize("scenario", SCENARIOS)
def test_m2_ops_chain(db_session, scenario):
    incident = FaultInjectionService(db_session).inject(scenario)
    run = AgentService(db_session).start(str(incident.id))
    assert run.status == "awaiting_approval"

    approval = db_session.scalar(
        select(Approval).where(
            Approval.run_id == run.id, Approval.type == "plan"
        )
    )
    assert approval is not None

    result = ApprovalService(db_session).decide(
        str(approval.id), "ops", "approve", "自动验收"
    )
    db_session.refresh(incident)
    assert result.status == "succeeded"
    assert incident.status == "resolved"
    assert result.verification is not None and result.verification["passed"]
    assert result.postmortem


def test_l2_step_approval_resumes(db_session):
    incident = FaultInjectionService(db_session).inject("freshness_breach")
    run = AgentService(db_session, llm=L2MockLLM()).start(str(incident.id))
    assert run.status == "awaiting_approval"

    plan_approval = db_session.scalar(
        select(Approval).where(
            Approval.run_id == run.id, Approval.type == "plan"
        )
    )
    assert plan_approval is not None
    plan_approval_id = str(plan_approval.id)

    run = ApprovalService(db_session).decide(
        plan_approval_id, "ops", "approve", "批准方案"
    )
    assert run.status == "awaiting_approval"
    assert len(run.execution_results or []) == 1
    assert (run.execution_results or [])[0]["tool_name"] == "notify_owner"

    step_approval = db_session.scalar(
        select(Approval).where(
            Approval.run_id == run.id,
            Approval.type == "step",
            Approval.status == "pending",
        )
    )
    assert step_approval is not None
    assert step_approval.step_index == 2
    step_approval_id = str(step_approval.id)

    run = ApprovalService(db_session).decide(
        step_approval_id, "ops", "approve", "确认重建分区"
    )
    assert run.status == "succeeded"
    assert [item["tool_name"] for item in run.execution_results or []] == [
        "notify_owner",
        "rebuild_partition",
    ]
    db_session.refresh(incident)
    assert incident.status == "resolved"


def test_agent_collects_memory_evidence(db_session):
    previous = FaultInjectionService(db_session).inject("job_failed")
    db_session.add(
        IncidentMemory(
            incident_id=previous.id,
            symptom="回款采集任务失败",
            root_cause="MySQL 连接失败导致采集任务中断",
            actions="rerun_job",
            outcome="resolved",
            metadata_json={},
        )
    )
    db_session.commit()

    incident = FaultInjectionService(db_session).inject("job_failed")
    run = AgentService(db_session).start(str(incident.id))
    evidence = list(
        db_session.scalars(select(Evidence).where(Evidence.run_id == run.id))
    )
    assert any(item.type == "memory" for item in evidence)


def test_cancel_agent_run_closes_pending_approvals(db_session):
    incident = FaultInjectionService(db_session).inject("job_failed")
    run = AgentService(db_session).start(str(incident.id))

    cancelled = AgentService(db_session).cancel(str(run.id), "ops")
    assert cancelled.status == "cancelled"
    assert cancelled.stage == "cancelled"

    db_session.refresh(incident)
    assert incident.status == "cancelled"

    approval = db_session.scalar(
        select(Approval).where(
            Approval.run_id == run.id, Approval.type == "plan"
        )
    )
    assert approval is not None
    assert approval.status == "cancelled"
    with pytest.raises(ApiError) as exc:
        ApprovalService(db_session).decide(
            str(approval.id), "ops", "approve", "late approval"
        )
    assert exc.value.status_code == 409
