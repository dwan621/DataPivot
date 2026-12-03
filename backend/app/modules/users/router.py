from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.errors import ApiError
from app.models import Role, User
from app.modules.users import service
from app.modules.users.schemas import (
    PasswordReset,
    PermissionList,
    PermissionRead,
    RoleCreate,
    RoleList,
    RoleRead,
    RoleUpdate,
    UserCreate,
    UserDepartmentRead,
    UserList,
    UserRead,
    UserUpdate,
)
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/users", tags=["users"])
roles_router = APIRouter(prefix="/roles", tags=["roles"])
permissions_router = APIRouter(prefix="/permissions", tags=["permissions"])

AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def _to_read(user: User) -> UserRead:
    return UserRead(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        is_active=user.is_active,
        roles=sorted({role.code for role in user.roles}),
        departments=[
            UserDepartmentRead(id=str(item.id), name=item.name, code=item.code)
            for item in sorted(user.departments, key=lambda dept: dept.name)
        ],
    )


def _role_read(role: Role) -> RoleRead:
    return RoleRead(
        id=str(role.id),
        code=role.code,
        name=role.name,
        description=role.description,
        permissions=sorted({permission.code for permission in role.permissions}),
    )


def _audit(
    db: DbDep,
    admin: User,
    request: Request,
    action: str,
    resource_type: str,
    resource_id: str,
    after: dict | None = None,
) -> None:
    AuditService(db).record(
        actor_type="user",
        actor_id=str(admin.id),
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        after=after,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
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
    _audit(
        db,
        admin,
        request,
        "user.create",
        "user",
        str(user.id),
        {"username": user.username, "roles": sorted({r.code for r in user.roles})},
    )
    return _to_read(user)


@router.put("/{user_id}", response_model=UserRead)
def update_user(
    user_id: str,
    payload: UserUpdate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
) -> UserRead:
    if user_id == str(admin.id) and payload.is_active is False:
        raise ApiError("self_disable", "不能禁用当前登录账号", status_code=400)
    user = service.update_user(db, service.get_user(db, user_id), payload)
    _audit(
        db,
        admin,
        request,
        "user.update",
        "user",
        str(user.id),
        {
            "display_name": user.display_name,
            "is_active": user.is_active,
            "roles": sorted({r.code for r in user.roles}),
        },
    )
    return _to_read(user)


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    user_id: str,
    payload: PasswordReset,
    db: DbDep,
    admin: AdminUser,
    request: Request,
) -> None:
    user = service.get_user(db, user_id)
    service.reset_password(db, user, payload.password)
    _audit(db, admin, request, "user.reset_password", "user", str(user.id))


@roles_router.get("", response_model=RoleList)
def list_roles(db: DbDep, _: AdminUser) -> RoleList:
    return RoleList(items=[_role_read(role) for role in service.list_roles(db)])


@roles_router.post("", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(
    payload: RoleCreate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
) -> RoleRead:
    role = service.create_role(db, payload)
    _audit(
        db,
        admin,
        request,
        "role.create",
        "role",
        str(role.id),
        {"code": role.code, "permissions": payload.permissions},
    )
    return _role_read(role)


@roles_router.put("/{role_id}", response_model=RoleRead)
def update_role(
    role_id: str,
    payload: RoleUpdate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
) -> RoleRead:
    role = service.update_role(db, service.get_role(db, role_id), payload)
    _audit(
        db,
        admin,
        request,
        "role.update",
        "role",
        str(role.id),
        {
            "name": role.name,
            "permissions": sorted({p.code for p in role.permissions}),
        },
    )
    return _role_read(role)


@permissions_router.get("", response_model=PermissionList)
def list_permissions(db: DbDep, _: AdminUser) -> PermissionList:
    return PermissionList(
        items=[
            PermissionRead(
                id=str(permission.id),
                code=permission.code,
                name=permission.name,
                type=permission.type,
            )
            for permission in service.list_permissions(db)
        ]
    )
