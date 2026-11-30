import os

from sqlalchemy import select

from app.db import get_session_factory
from app.models import Permission, Role, User
from app.security.passwords import hash_password

PERMISSIONS: dict[str, str] = {
    "ops:read": "运维只读",
    "ops:approve": "运维审批",
    "dev:write": "数据开发",
    "governance:write": "数据治理",
    "metric:write": "指标管理",
    "service:write": "数据服务",
    "system:admin": "系统管理",
    "qa:ask": "智能问数",
    "knowledge:write": "知识库管理",
    "catalog:read": "目录只读",
    "catalog:write": "目录管理",
    "metric:read": "指标只读",
}

ROLE_PERMISSIONS: dict[str, tuple[str, list[str]]] = {
    "admin": ("平台管理员", list(PERMISSIONS)),
    "ops": ("数据运维工程师", ["ops:read", "ops:approve", "qa:ask", "catalog:read"]),
    "engineer": (
        "数据工程师",
        [
            "dev:write",
            "governance:write",
            "metric:write",
            "service:write",
            "qa:ask",
            "catalog:read",
            "catalog:write",
            "metric:read",
        ],
    ),
    "analyst": (
        "数据分析师",
        ["metric:write", "service:write", "qa:ask", "catalog:read", "metric:read"],
    ),
    "viewer": ("业务用户", ["qa:ask"]),
}

USERS: list[tuple[str, str, list[str]]] = [
    ("admin", "平台管理员", ["admin"]),
    ("ops", "数据运维工程师", ["ops"]),
    ("engineer", "数据工程师", ["engineer"]),
    ("analyst", "数据分析师", ["analyst"]),
    ("viewer", "业务用户", ["viewer"]),
]


def seed() -> None:
    password = os.getenv("SEED_PASSWORD", "DataPivot@2026")

    with get_session_factory()() as db:
        permissions: dict[str, Permission] = {}
        for code, name in PERMISSIONS.items():
            permission = db.scalar(select(Permission).where(Permission.code == code))
            if permission is None:
                permission = Permission(code=code, name=name, type="action")
                db.add(permission)
                db.flush()
            else:
                permission.name = name
            permissions[code] = permission

        roles: dict[str, Role] = {}
        for code, (name, permission_codes) in ROLE_PERMISSIONS.items():
            role = db.scalar(select(Role).where(Role.code == code))
            if role is None:
                role = Role(code=code, name=name)
                db.add(role)
                db.flush()
            else:
                role.name = name
            role.permissions = [permissions[code] for code in permission_codes]
            roles[code] = role

        for username, display_name, role_codes in USERS:
            user = db.scalar(select(User).where(User.username == username))
            if user is None:
                user = User(
                    username=username,
                    password_hash=hash_password(password),
                    display_name=display_name,
                    is_active=True,
                )
                db.add(user)
                db.flush()
            user.roles = [roles[code] for code in role_codes]

        db.commit()


if __name__ == "__main__":
    seed()
    print("seed complete")
