from sqlalchemy import select

from app.modules.agent.models import AgentStep
from app.modules.agent.service import AgentService
from app.modules.incident.schemas import AlertCreate
from app.modules.incident.service import IncidentService


def test_agent_stops_at_approval_with_evidence(db_session):
    incident = IncidentService(db_session).create_from_alert(
        AlertCreate(
            source_type="job_failed",
            source_id="payment_ingestion",
            title="回款采集任务失败",
        )
    )
    run = AgentService(db_session).start(str(incident.id))

    assert run.status == "awaiting_approval"
    assert run.root_cause is not None
    assert run.root_cause["evidence_ids"]
    assert run.plan is not None
    assert run.plan["steps"]

    steps = list(
        db_session.scalars(select(AgentStep).where(AgentStep.run_id == run.id))
    )
    assert len(steps) >= 6


def test_agent_trace_lists_steps(db_session):
    incident = IncidentService(db_session).create_from_alert(
        AlertCreate(source_type="job_failed", source_id="payment_ingestion", title="t")
    )
    service = AgentService(db_session)
    run = service.start(str(incident.id))
    steps = service.list_steps(str(run.id))
    assert len(steps) >= 6
    assert steps[-1].node == "await_approval"
