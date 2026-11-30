from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.models import User
from app.modules.users import service
from app.modules.users.schemas import (
    RoleList,
    RoleRead,
    UserCreate,
    UserList,
    UserRead,
)
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/users", tags=["users"])
roles_router = APIRouter(prefix="/roles", tags=["roles"])

AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def _to_read(user: User) -> UserRead:
    return UserRead(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        is_active=user.is_active,
        roles=sorted({role.code for role in user.roles}),
    )


@router.get("", response_model=UserList)
def list_users(
    db: DbDep,
    _: AdminUser,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> UserList:
    users, total = service.list_users(db, limit=page_size, offset=(page - 1) * page_size)
    return UserList(items=[_to_read(user) for user in users], total=total)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
) -> UserRead:
    user = service.create_user(db, payload)
    AuditService(db).record(
        actor_type="user",
        actor_id=str(admin.id),
        action="user.create",
        resource_type="user",
        resource_id=str(user.id),
        after={
            "username": user.username,
            "roles": sorted({role.code for role in user.roles}),
        },
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )
    return _to_read(user)


@roles_router.get("", response_model=RoleList)
def list_roles(db: DbDep, _: AdminUser) -> RoleList:
    return RoleList(
        items=[
            RoleRead(
                id=str(role.id),
                code=role.code,
                name=role.name,
                description=role.description,
            )
            for role in service.list_roles(db)
        ]
    )
