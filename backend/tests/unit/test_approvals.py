from sqlalchemy import select

from app.modules.agent.service import AgentService
from app.modules.approval.models import Approval, Postmortem
from app.modules.approval.service import ApprovalService
from app.modules.incident.schemas import AlertCreate
from app.modules.incident.service import IncidentService


def _start(db_session):
    incident = IncidentService(db_session).create_from_alert(
        AlertCreate(
            source_type="job_failed",
            source_id="payment_ingestion",
            title="回款采集任务失败",
        )
    )
    run = AgentService(db_session).start(str(incident.id))
    approval = db_session.scalar(
        select(Approval).where(
            Approval.run_id == run.id, Approval.type == "plan"
        )
    )
    assert approval is not None
    return incident, run, approval


def test_approve_executes_and_resolves(db_session):
    incident, run, approval = _start(db_session)
    result = ApprovalService(db_session).decide(
        str(approval.id), "ops", "approve", "同意"
    )
    db_session.refresh(incident)
    assert result.status == "succeeded"
    assert incident.status == "resolved"
    assert result.execution_results
    postmortem = db_session.scalar(
        select(Postmortem).where(Postmortem.run_id == run.id)
    )
    assert postmortem is not None


def test_reject_cancels_run_and_incident(db_session):
    incident, run, approval = _start(db_session)
    result = ApprovalService(db_session).decide(
        str(approval.id), "ops", "reject", "暂不处理"
    )
    db_session.refresh(incident)
    assert result.status == "cancelled"
    assert incident.status == "cancelled"
