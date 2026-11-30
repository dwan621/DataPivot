import pytest
from sqlalchemy import select

from app.modules.agent.service import AgentService
from app.modules.approval.models import Approval
from app.modules.approval.service import ApprovalService
from app.modules.incident.fault_injection import FaultInjectionService

SCENARIOS = ["job_failed", "quality_failed", "freshness_breach", "metric_anomaly"]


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
