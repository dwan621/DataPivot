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
    "knowledge:read": "知识库只读",
    "ai:read": "模型网关只读",
    "ai:write": "模型网关管理",
    "catalog:read": "目录只读",
    "catalog:write": "目录管理",
    "metric:read": "指标只读",
}

ROLE_PERMISSIONS: dict[str, tuple[str, list[str]]] = {
    "admin": ("平台管理员", list(PERMISSIONS)),
    "ops": (
        "数据运维工程师",
        ["ops:read", "ops:approve", "qa:ask", "catalog:read", "ai:read", "knowledge:read"],
    ),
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
            "ai:read",
            "ai:write",
            "knowledge:read",
            "knowledge:write",
        ],
    ),
    "analyst": (
        "数据分析师",
        [
            "metric:write",
            "service:write",
            "qa:ask",
            "catalog:read",
            "metric:read",
            "ai:read",
            "knowledge:read",
        ],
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
            else:
                user.password_hash = hash_password(password)
            user.roles = [roles[code] for code in role_codes]

        db.commit()
        _seed_ai(db)


SEED_KNOWLEDGE_DOCUMENTS: list[dict[str, object]] = [
    {
        "title": "回款率指标口径",
        "content": (
            "回款率 = 本期回款金额 / 本期应收合同金额 × 100%。"
            "指标编码 collection_rate，数据来源 dws_project_monthly，"
            "按项目所属月份与区域统计。回款金额为负数时按 0 处理；"
            "回款率超过 100% 时需要核查是否存在预收款或合同变更。"
            "该口径适用于经营看板、数据服务与智能问数。"
        ),
        "tags": ["指标", "回款率", "口径"],
    },
    {
        "title": "项目收入确认口径",
        "content": (
            "通信工程项目收入按完工进度确认：收入 = 合同金额 × 完工进度。"
            "完工进度以甲方确认的工程量清单为准，未确认部分计入合同资产。"
            "项目成本按实际发生额归集，收入与成本必须在同一会计期间匹配。"
        ),
        "tags": ["收入", "项目", "财务"],
    },
    {
        "title": "数据分级与共享规范",
        "content": (
            "平台数据分为三级：L1 公开数据可跨部门共享；L2 内部数据仅限本部门；"
            "L3 敏感数据（客户合同、结算单、人员信息）必须脱敏并经数据Owner审批。"
            "知识库文档默认 public，涉及敏感口径时设置为 restricted 并指定可访问角色。"
        ),
        "tags": ["治理", "安全", "分级"],
    },
]


def _seed_ai(db: object) -> None:
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.modules.ai.knowledge import KnowledgeService
    from app.modules.ai.models import KbDocument, ModelDef, ModelProvider
    from app.modules.ai.schemas import KnowledgeDocumentCreate

    if not isinstance(db, Session):
        return

    provider = db.scalar(select(ModelProvider).where(ModelProvider.name == "mock"))
    if provider is None:
        provider = ModelProvider(
            name="mock",
            type="mock",
            base_url="",
            enabled=True,
            timeout_s=30,
        )
        db.add(provider)
        db.flush()

    existing_models = {
        model.name
        for model in db.scalars(
            select(ModelDef).where(ModelDef.provider_id == provider.id)
        )
    }
    if "mock-chat" not in existing_models:
        db.add(
            ModelDef(
                provider_id=provider.id,
                name="mock-chat",
                display_name="Mock Chat",
                capability="chat",
                is_default=True,
                priority=10,
            )
        )
    if "mock-embedding" not in existing_models:
        db.add(
            ModelDef(
                provider_id=provider.id,
                name="mock-embedding",
                display_name="Mock Embedding",
                capability="embedding",
                is_default=True,
                priority=10,
            )
        )
    db.commit()

    document_count = int(db.scalar(select(func.count()).select_from(KbDocument)) or 0)
    if document_count > 0:
        return
    service = KnowledgeService(db)
    for document in SEED_KNOWLEDGE_DOCUMENTS:
        service.create_document(
            KnowledgeDocumentCreate(**document),  # type: ignore[arg-type]
            None,
        )


if __name__ == "__main__":
    seed()
    print("seed complete")
