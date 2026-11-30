from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.models import User
from app.modules.agent.schemas import AgentRunRead, AgentStepRead
from app.modules.agent.service import AgentService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["agent"])
ReadUser = Annotated[User, Depends(require_permission("ops:read"))]
ApproveUser = Annotated[User, Depends(require_permission("ops:approve"))]


def get_agent_service(db: DbDep) -> AgentService:
    return AgentService(db)


AgentDep = Annotated[AgentService, Depends(get_agent_service)]


@router.post("/incidents/{incident_id}/agent-runs", response_model=AgentRunRead, status_code=201)
def start_agent_run(incident_id: str, _: ApproveUser, service: AgentDep) -> AgentRunRead:
    return AgentRunRead.model_validate(service.start(incident_id))


@router.get("/agent-runs/{run_id}", response_model=AgentRunRead)
def get_agent_run(run_id: str, _: ReadUser, service: AgentDep) -> AgentRunRead:
    return AgentRunRead.model_validate(service.get_run(run_id))


@router.get("/agent-runs", response_model=list[AgentRunRead])
def list_agent_runs(
    _: ReadUser,
    service: AgentDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[AgentRunRead]:
    items, _total = service.list_runs(page_size, (page - 1) * page_size)
    return [AgentRunRead.model_validate(item) for item in items]


@router.get("/agent-runs/{run_id}/trace", response_model=list[AgentStepRead])
def get_agent_trace(run_id: str, _: ReadUser, service: AgentDep) -> list[AgentStepRead]:
    return [AgentStepRead.model_validate(step) for step in service.list_steps(run_id)]


@router.get("/agent-runs/{run_id}/events")
def stream_agent_events(
    run_id: str, _: ReadUser, service: AgentDep
) -> StreamingResponse:
    return StreamingResponse(
        service.event_stream(run_id), media_type="text/event-stream"
    )


@router.post("/agent-runs/{run_id}/cancel", response_model=AgentRunRead)
def cancel_agent_run(
    run_id: str, user: ApproveUser, service: AgentDep
) -> AgentRunRead:
    return AgentRunRead.model_validate(service.cancel(run_id, user.username))
