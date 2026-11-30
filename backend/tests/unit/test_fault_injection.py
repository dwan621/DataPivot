from sqlalchemy import select

from app.modules.incident.models import IncidentEvent
from app.modules.incident.schemas import AlertCreate
from app.modules.incident.service import IncidentService


def test_job_failed_injection_creates_incident(client, admin_token):
    response = client.post(
        "/api/v1/admin/fault-injection/job_failed",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source_type"] == "job_failed"
    assert body["status"] == "open"


def test_transition_writes_event(db_session):
    service = IncidentService(db_session)
    incident = service.create_from_alert(
        AlertCreate(source_type="job_failed", source_id="x", title="测试事件")
    )
    service.transition(
        str(incident.id), "diagnosing", "status_changed", {"by": "test"}
    )
    events = list(
        db_session.scalars(
            select(IncidentEvent).where(IncidentEvent.incident_id == incident.id)
        )
    )
    assert events[-1].event_type == "status_changed"
