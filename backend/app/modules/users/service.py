from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Permission, Role, User
from app.modules.org.models import Department
from app.modules.users.schemas import (
    RoleCreate,
    RoleUpdate,
    UserCreate,
    UserUpdate,
)
from app.security.passwords import hash_password


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


def list_users(db: Session, limit: int, offset: int) -> tuple[list[User], int]:
    total = int(db.scalar(select(func.count()).select_from(User)) or 0)
    users = list(
        db.scalars(select(User).order_by(User.username).offset(offset).limit(limit))
    )
    return users, total


def get_user(db: Session, user_id: str) -> User:
    user = db.get(User, _uuid(user_id, "用户"))
    if user is None:
        raise ApiError("not_found", "用户不存在", status_code=404)
    return user


def _resolve_roles(db: Session, codes: list[str]) -> list[Role]:
    if not codes:
        return []
    roles = list(db.scalars(select(Role).where(Role.code.in_(codes))))
    if len(roles) != len(set(codes)):
        raise ApiError("invalid_roles", "存在未知角色", status_code=400)
    return roles


def _resolve_departments(db: Session, ids: list[str]) -> list[Department]:
    if not ids:
        return []
    keys = [_uuid(value, "部门") for value in ids]
    departments = list(db.scalars(select(Department).where(Department.id.in_(keys))))
    if len(departments) != len(set(keys)):
        raise ApiError("invalid_departments", "存在未知部门", status_code=400)
    return departments


def _ensure_not_last_admin(db: Session, user: User) -> None:
    if "admin" not in {role.code for role in user.roles}:
        return
    count = int(
        db.scalar(
            select(func.count(func.distinct(User.id)))
            .select_from(User)
            .join(User.roles)
            .where(Role.code == "admin", User.is_active.is_(True))
        )
        or 0
    )
    if count <= 1:
        raise ApiError("last_admin", "不能禁用或移除最后一个管理员", status_code=400)


def create_user(db: Session, payload: UserCreate) -> User:
    if db.scalar(select(User).where(User.username == payload.username)):
        raise ApiError("conflict", "用户名已存在", status_code=409)
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        email=payload.email,
        roles=_resolve_roles(db, payload.roles),
        departments=_resolve_departments(db, payload.department_ids),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user: User, payload: UserUpdate) -> User:
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.email is not None:
        user.email = payload.email
    if payload.roles is not None:
        roles = _resolve_roles(db, payload.roles)
        if "admin" not in {role.code for role in roles}:
            _ensure_not_last_admin(db, user)
        user.roles = roles
    if payload.department_ids is not None:
        user.departments = _resolve_departments(db, payload.department_ids)
    if payload.is_active is not None:
        if not payload.is_active:
            _ensure_not_last_admin(db, user)
        user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return user


def reset_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    db.commit()


def list_roles(db: Session) -> list[Role]:
    return list(db.scalars(select(Role).order_by(Role.code)))


def get_role(db: Session, role_id: str) -> Role:
    role = db.get(Role, _uuid(role_id, "角色"))
    if role is None:
        raise ApiError("not_found", "角色不存在", status_code=404)
    return role


def _resolve_permissions(db: Session, codes: list[str]) -> list[Permission]:
    if not codes:
        return []
    permissions = list(
        db.scalars(select(Permission).where(Permission.code.in_(codes)))
    )
    if len(permissions) != len(set(codes)):
        raise ApiError("invalid_permissions", "存在未知权限", status_code=400)
    return permissions


def create_role(db: Session, payload: RoleCreate) -> Role:
    if db.scalar(select(Role).where(Role.code == payload.code)):
        raise ApiError("conflict", "角色编码已存在", status_code=409)
    role = Role(
        code=payload.code,
        name=payload.name,
        description=payload.description,
        permissions=_resolve_permissions(db, payload.permissions),
    )
    db.add(role)
    db.commit()
    db.refresh(role)
    return role


def update_role(db: Session, role: Role, payload: RoleUpdate) -> Role:
    if payload.name is not None:
        role.name = payload.name
    if payload.description is not None:
        role.description = payload.description
    if payload.permissions is not None:
        if role.code == "admin" and "system:admin" not in payload.permissions:
            raise ApiError(
                "last_admin", "admin 角色必须保留 system:admin 权限", status_code=400
            )
        role.permissions = _resolve_permissions(db, payload.permissions)
    db.commit()
    db.refresh(role)
    return role


def list_permissions(db: Session) -> list[Permission]:
    return list(db.scalars(select(Permission).order_by(Permission.code)))
