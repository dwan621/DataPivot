from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import ApiError
from app.models import User
from app.modules.auth.schemas import DepartmentBrief, TokenResponse
from app.modules.org.models import Department
from app.security.jwt import create_access_token, create_refresh_token
from app.security.passwords import verify_password


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def roles_and_permissions(user: User) -> tuple[list[str], list[str]]:
    roles = sorted({role.code for role in user.roles})
    permissions = sorted(
        {permission.code for role in user.roles for permission in role.permissions}
    )
    return roles, permissions


def department_briefs(user: User) -> list[DepartmentBrief]:
    return [
        DepartmentBrief(id=str(department.id), name=department.name, code=department.code)
        for department in sorted(user.departments, key=lambda item: item.name)
    ]


def resolve_department(
    user: User, department_id: uuid.UUID | None
) -> Department | None:
    if department_id is None:
        return user.departments[0] if user.departments else None
    for department in user.departments:
        if department.id == department_id:
            return department
    raise ApiError("invalid_department", "无权访问该部门", status_code=403)


def issue_tokens(user: User, department_id: str | None = None) -> TokenResponse:
    roles, permissions = roles_and_permissions(user)
    if department_id is None and user.departments:
        department_id = str(user.departments[0].id)
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(
            str(user.id),
            roles,
            permissions,
            department_id=department_id,
        ),
        refresh_token=create_refresh_token(
            str(user.id),
            department_id=department_id,
        ),
        expires_in=settings.jwt_access_ttl_minutes * 60,
        active_department_id=department_id,
    )
