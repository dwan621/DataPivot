from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import User
from app.modules.approval.models import ApprovalAction, ApprovalTicket
from app.modules.approval.schemas import TicketCreate
from app.modules.org.models import Department

ALLOWED_TICKET_TYPES = {
    "api_review",
    "asset_permission",
    "push_work_order",
    "quality_whitelist",
}


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


def is_admin(user: User) -> bool:
    return "admin" in {role.code for role in user.roles} or any(
        permission.code == "system:admin"
        for role in user.roles
        for permission in role.permissions
    )


def department_ids(user: User) -> set[uuid.UUID]:
    return {department.id for department in user.departments}


class ApprovalService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _visible_filter(self, user: User) -> Any:
        if is_admin(user):
            return None
        dept_ids = department_ids(user)
        conditions = [ApprovalTicket.applicant_id == user.id]
        if dept_ids:
            conditions.append(ApprovalTicket.department_id.in_(dept_ids))
        return or_(*conditions)

    def list_tickets(
        self,
        user: User,
        status: str | None,
        ticket_type: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[ApprovalTicket], int]:
        base = select(ApprovalTicket)
        count = select(func.count()).select_from(ApprovalTicket)
        visible = self._visible_filter(user)
        if visible is not None:
            base = base.where(visible)
            count = count.where(visible)
        if status:
            base = base.where(ApprovalTicket.status == status)
            count = count.where(ApprovalTicket.status == status)
        if ticket_type:
            base = base.where(ApprovalTicket.ticket_type == ticket_type)
            count = count.where(ApprovalTicket.ticket_type == ticket_type)
        total = int(self.db.scalar(count) or 0)
        items = list(
            self.db.scalars(
                base.order_by(ApprovalTicket.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def get_ticket(self, ticket_id: str, user: User) -> ApprovalTicket:
        ticket = self.db.get(ApprovalTicket, _uuid(ticket_id, "审批"))
        if ticket is None:
            raise ApiError("not_found", "审批票据不存在", status_code=404)
        if not is_admin(user):
            own = ticket.applicant_id == user.id
            same_dept = ticket.department_id in department_ids(user)
            if not own and not same_dept:
                raise ApiError("forbidden", "无权查看该审批票据", status_code=403)
        return ticket

    def create_ticket(self, user: User, payload: TicketCreate) -> ApprovalTicket:
        if payload.ticket_type not in ALLOWED_TICKET_TYPES:
            raise ApiError("invalid_ticket_type", "未知审批类型", status_code=400)
        if payload.department_id is not None and self.db.get(
            Department, payload.department_id
        ) is None:
            raise ApiError("invalid_department", "部门不存在", status_code=400)
        ticket = ApprovalTicket(
            ticket_type=payload.ticket_type,
            business_id=payload.business_id,
            title=payload.title,
            status="pending",
            applicant_id=user.id,
            department_id=payload.department_id,
            payload=payload.payload,
        )
        self.db.add(ticket)
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def act(
        self,
        ticket_id: str,
        action: str,
        actor: User,
        note: str | None,
    ) -> ApprovalTicket:
        ticket = self.db.get(ApprovalTicket, _uuid(ticket_id, "审批"))
        if ticket is None:
            raise ApiError("not_found", "审批票据不存在", status_code=404)
        if ticket.status != "pending":
            raise ApiError("invalid_status", "审批票据已处理", status_code=409)
        if action == "cancel" and ticket.applicant_id != actor.id and not is_admin(actor):
            raise ApiError("forbidden", "只能撤回自己提交的申请", status_code=403)
        ticket.status = {
            "approve": "approved",
            "reject": "rejected",
            "cancel": "cancelled",
        }[action]
        self.db.add(
            ApprovalAction(
                ticket_id=ticket.id,
                action=action,
                actor_id=actor.id,
                note=note,
            )
        )
        self.db.commit()
        self.db.refresh(ticket)
        return ticket
