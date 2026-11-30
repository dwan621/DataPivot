from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.models import User
from app.modules.agent.schemas import AgentRunRead
from app.modules.approval.schemas import ApprovalDecision, ApprovalRead
from app.modules.approval.service import ApprovalService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["approvals"])
ApproveUser = Annotated[User, Depends(require_permission("ops:approve"))]


def get_approval_service(db: DbDep) -> ApprovalService:
    return ApprovalService(db)


ServiceDep = Annotated[ApprovalService, Depends(get_approval_service)]


@router.get("/approvals", response_model=list[ApprovalRead])
def list_approvals(
    _: ApproveUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[ApprovalRead]:
    items = service.list_pending(page_size, (page - 1) * page_size)
    return [ApprovalRead.model_validate(item) for item in items]


@router.post("/approvals/{approval_id}/decide", response_model=AgentRunRead)
def decide_approval(
    approval_id: str,
    payload: ApprovalDecision,
    user: ApproveUser,
    service: ServiceDep,
) -> AgentRunRead:
    run = service.decide(
        approval_id, user.username, payload.decision, payload.comment
    )
    return AgentRunRead.model_validate(run)
