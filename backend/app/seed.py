import os

from sqlalchemy import delete, or_, select

from app.db import get_session_factory
from app.models import Permission, Role, User, role_permissions
from app.modules.design.models import TableLayer, ThemeDomainLayer
from app.modules.org.models import Department
from app.security.passwords import hash_password

PERMISSIONS: dict[str, str] = {
    "ops:read": "数据运维只读",
    "dev:write": "数据开发",
    "governance:write": "数据治理",
    "metric:write": "指标管理",
    "service:write": "数据服务",
    "system:admin": "系统管理",
    "catalog:read": "目录只读",
    "catalog:write": "目录管理",
    "metric:read": "指标只读",
    "dashboard:read": "经营看板只读",
    "approval:manage": "审批处理",
    "admin:access": "统一大后台入口",
}

ROLE_PERMISSIONS: dict[str, tuple[str, list[str]]] = {
    "admin": ("平台管理员", list(PERMISSIONS)),
    "ops": (
        "数据运维工程师",
        [
            "ops:read",
            "catalog:read",
            "metric:read",
            "dashboard:read",
            "governance:write",
            "approval:manage",
        ],
    ),
    "engineer": (
        "数据工程师",
        [
            "dev:write",
            "ops:read",
            "governance:write",
            "metric:write",
            "service:write",
            "catalog:read",
            "catalog:write",
            "metric:read",
            "dashboard:read",
        ],
    ),
    "analyst": (
        "数据分析师",
        [
            "metric:write",
            "service:write",
            "ops:read",
            "catalog:read",
            "metric:read",
            "dashboard:read",
        ],
    ),
    "viewer": ("业务用户", ["catalog:read", "metric:read", "dashboard:read"]),
}

USERS: list[tuple[str, str, list[str], list[str]]] = [
    ("admin", "平台管理员", ["admin"], ["hq", "east"]),
    ("ops", "数据运维工程师", ["ops"], ["east"]),
    ("engineer", "数据工程师", ["engineer"], ["east"]),
    ("analyst", "数据分析师", ["analyst"], ["hq"]),
    ("viewer", "业务用户", ["viewer"], ["hq"]),
]

DEPARTMENTS: list[tuple[str, str, str | None]] = [
    ("hq", "总部", None),
    ("east", "华东大区", "hq"),
    ("south", "华南大区", "hq"),
]

THEME_LAYERS = [("L1", "主题域分组", 1), ("L2", "主题域", 2), ("L3", "业务对象", 3)]
TABLE_LAYERS = [
    ("ODS", "贴源数据层", 1),
    ("DWD", "数据明细层", 2),
    ("DWS", "数据服务层", 3),
    ("DWM", "标签数据层", 4),
    ("APP", "应用数据层", 5),
]


def seed() -> None:
    password = os.getenv("SEED_PASSWORD", "123456")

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

        stale_permission_ids = list(
            db.scalars(
                select(Permission.id).where(
                    or_(
                        Permission.code.like("ai:%"),
                        Permission.code.like("agent:%"),
                    )
                )
            )
        )
        if stale_permission_ids:
            db.execute(
                delete(role_permissions).where(
                    role_permissions.c.permission_id.in_(stale_permission_ids)
                )
            )
            db.execute(delete(Permission).where(Permission.id.in_(stale_permission_ids)))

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

        departments: dict[str, Department] = {}
        for code, name, parent_code in DEPARTMENTS:
            department = db.scalar(select(Department).where(Department.code == code))
            if department is None:
                department = Department(name=name, code=code, path="")
                db.add(department)
                db.flush()
            else:
                department.name = name
            department.parent_id = (
                departments[parent_code].id if parent_code is not None else None
            )
            departments[code] = department
        for code, _, parent_code in DEPARTMENTS:
            department = departments[code]
            prefix = departments[parent_code].path if parent_code else ""
            department.path = f"{prefix}/{code}"

        for code, name, level in THEME_LAYERS:
            layer = db.scalar(
                select(ThemeDomainLayer).where(ThemeDomainLayer.code == code)
            )
            if layer is None:
                db.add(
                    ThemeDomainLayer(
                        level=level,
                        code=code,
                        name=name,
                        custom_attributes=[],
                        locked=True,
                    )
                )
        for code, name, sort_order in TABLE_LAYERS:
            layer = db.scalar(select(TableLayer).where(TableLayer.code == code))
            if layer is None:
                db.add(
                    TableLayer(
                        code=code,
                        name=name,
                        description=name,
                        sort_order=sort_order,
                        locked=True,
                    )
                )

        for username, display_name, role_codes, department_codes in USERS:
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
            else:
                user.password_hash = hash_password(password)
            user.roles = [roles[code] for code in role_codes]
            user.departments = [departments[code] for code in department_codes]

        db.commit()


if __name__ == "__main__":
    seed()
    print("seed complete")
