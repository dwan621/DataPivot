from __future__ import annotations

import hashlib
import uuid

import sqlglot
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlglot import exp

from app.errors import ApiError
from app.models import User
from app.modules.policy.models import DataPolicy
from app.modules.policy.schemas import DataPolicyCreate, DataPolicyUpdate

MASK_TYPES = {"full", "partial", "hash"}


def mask_value(value: object, mask_type: str) -> object:
    if value is None:
        return value
    text = str(value)
    if mask_type == "full":
        return "***"
    if mask_type == "hash":
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
    if len(text) <= 4:
        return "***"
    return text[:2] + "*" * (len(text) - 4) + text[-2:]


def extract_tables(sql: str) -> set[str]:
    try:
        statements = sqlglot.parse(sql)
    except Exception:
        return set()
    tables: set[str] = set()
    for statement in statements:
        if statement is None:
            continue
        for table in statement.find_all(exp.Table):
            if table.name:
                tables.add(table.name.lower())
    return tables


class PolicyService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_policies(self, limit: int, offset: int) -> tuple[list[DataPolicy], int]:
        total = int(self.db.scalar(select(func.count()).select_from(DataPolicy)) or 0)
        items = list(
            self.db.scalars(
                select(DataPolicy)
                .order_by(DataPolicy.name)
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def _get(self, policy_id: str) -> DataPolicy:
        try:
            key = uuid.UUID(policy_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的策略 ID", status_code=400) from exc
        policy = self.db.get(DataPolicy, key)
        if policy is None:
            raise ApiError("not_found", "策略不存在", status_code=404)
        return policy

    def create(self, payload: DataPolicyCreate) -> DataPolicy:
        if self.db.scalar(select(DataPolicy).where(DataPolicy.name == payload.name)):
            raise ApiError("conflict", "策略名称已存在", status_code=409)
        if payload.mask_type is not None and payload.mask_type not in MASK_TYPES:
            raise ApiError("invalid_mask", "未知脱敏方式", status_code=400)
        policy = DataPolicy(**payload.model_dump())
        self.db.add(policy)
        self.db.commit()
        self.db.refresh(policy)
        return policy

    def update(self, policy_id: str, payload: DataPolicyUpdate) -> DataPolicy:
        policy = self._get(policy_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "name" in updates
            and updates["name"] != policy.name
            and self.db.scalar(
                select(DataPolicy).where(DataPolicy.name == updates["name"])
            )
        ):
            raise ApiError("conflict", "策略名称已存在", status_code=409)
        for key, value in updates.items():
            setattr(policy, key, value)
        self.db.commit()
        self.db.refresh(policy)
        return policy

    def delete(self, policy_id: str) -> None:
        policy = self._get(policy_id)
        self.db.delete(policy)
        self.db.commit()

    @staticmethod
    def _subjects(user: User) -> set[tuple[str, str]]:
        pairs = {("user", user.username), ("*", "*")}
        pairs.update(("role", role.code) for role in user.roles)
        return pairs

    def _policies_for(self, user: User) -> list[DataPolicy]:
        subjects = self._subjects(user)
        policies = list(
            self.db.scalars(select(DataPolicy).where(DataPolicy.enabled.is_(True)))
        )
        return [
            policy
            for policy in policies
            if (policy.subject_type, policy.subject) in subjects
        ]

    def authorize(self, user: User, tables: set[str]) -> dict[str, str]:
        """Return {column: mask_type}; raise 403 when a table is denied."""
        if not tables or "admin" in {role.code for role in user.roles}:
            return {}
        policies = self._policies_for(user)
        table_key = {table.lower() for table in tables}

        denied_tables = {
            policy.table_name.lower()
            for policy in policies
            if policy.effect == "deny"
            and policy.table_name != "*"
            and (policy.column_name is None or policy.column_name == "*")
        }
        denied_all = any(
            policy.effect == "deny"
            and policy.table_name == "*"
            and (policy.column_name is None or policy.column_name == "*")
            for policy in policies
        )
        if denied_all or table_key & denied_tables:
            raise ApiError("forbidden", "无权访问该数据表", status_code=403)

        allowed = {
            policy.table_name.lower()
            for policy in policies
            if policy.effect == "allow"
            and policy.table_name != "*"
            and (policy.column_name is None or policy.column_name == "*")
        }
        allow_all = any(
            policy.effect == "allow"
            and policy.table_name == "*"
            and (policy.column_name is None or policy.column_name == "*")
            for policy in policies
        )
        if allowed and not allow_all and not table_key <= allowed:
            raise ApiError("forbidden", "无权访问该数据表", status_code=403)

        masks: dict[str, str] = {}
        for policy in policies:
            if policy.table_name not in {"*", *table_key}:
                continue
            column: str | None = policy.column_name
            if column in (None, "*"):
                continue
            if policy.effect == "deny":
                masks[column] = "full"
            elif policy.mask_type in MASK_TYPES:
                masks[column] = str(policy.mask_type)
        return masks

    @staticmethod
    def mask_rows(
        columns: list[str], rows: list[list[object]], masks: dict[str, str]
    ) -> list[list[object]]:
        if not masks:
            return rows
        indexes = {
            index: masks[column]
            for index, column in enumerate(columns)
            if column in masks
        }
        if not indexes:
            return rows
        return [
            [
                mask_value(value, indexes[index]) if index in indexes else value
                for index, value in enumerate(row)
            ]
            for row in rows
        ]
