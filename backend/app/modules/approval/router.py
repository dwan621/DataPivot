from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.models import User
from app.modules.approval.schemas import (
    TicketActionRequest,
    TicketCreate,
    TicketList,
    TicketRead,
)
from app.modules.approval.service import ApprovalService
from app.security.current_user import CurrentUser, DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/approvals", tags=["approval"])

ManageUser = Annotated[User, Depends(require_permission("approval:manage"))]


def get_service(db: DbDep) -> ApprovalService:
    return ApprovalService(db)


ServiceDep = Annotated[ApprovalService, Depends(get_service)]


def _audit(
    db: DbDep,
    actor: User,
    request: Request,
    action: str,
    ticket_id: str,
    after: dict | None = None,
) -> None:
    AuditService(db).record(
        actor_type="user",
        actor_id=str(actor.id),
        action=action,
        resource_type="approval_ticket",
        resource_id=ticket_id,
        after=after,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )


@router.get("", response_model=TicketList)
def list_tickets(
    user: CurrentUser,
    service: ServiceDep,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    ticket_type: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> TicketList:
    items, total = service.list_tickets(
        user, status_filter, ticket_type, page_size, (page - 1) * page_size
    )
    return TicketList(
        items=[TicketRead.model_validate(item) for item in items], total=total
    )


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    user: CurrentUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> TicketRead:
    ticket = service.create_ticket(user, payload)
    _audit(
        db,
        user,
        request,
        "approval.create",
        str(ticket.id),
        {"ticket_type": ticket.ticket_type, "business_id": ticket.business_id},
    )
    return TicketRead.model_validate(ticket)


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(
    ticket_id: str, user: CurrentUser, service: ServiceDep
) -> TicketRead:
    return TicketRead.model_validate(service.get_ticket(ticket_id, user))


@router.post("/{ticket_id}/approve", response_model=TicketRead)
def approve_ticket(
    ticket_id: str,
    payload: TicketActionRequest,
    user: ManageUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> TicketRead:
    ticket = service.act(ticket_id, "approve", user, payload.note)
    _audit(
        db, user, request, "approval.approve", ticket_id, {"status": ticket.status}
    )
    return TicketRead.model_validate(ticket)


@router.post("/{ticket_id}/reject", response_model=TicketRead)
def reject_ticket(
    ticket_id: str,
    payload: TicketActionRequest,
    user: ManageUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> TicketRead:
    ticket = service.act(ticket_id, "reject", user, payload.note)
    _audit(db, user, request, "approval.reject", ticket_id, {"status": ticket.status})
    return TicketRead.model_validate(ticket)


@router.post("/{ticket_id}/cancel", response_model=TicketRead)
def cancel_ticket(
    ticket_id: str,
    payload: TicketActionRequest,
    user: CurrentUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> TicketRead:
    ticket = service.act(ticket_id, "cancel", user, payload.note)
    _audit(db, user, request, "approval.cancel", ticket_id, {"status": ticket.status})
    return TicketRead.model_validate(ticket)
