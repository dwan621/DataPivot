from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.modules.governance.models import (
    QualityResult,
    QualityRule,
    QualityRun,
    StandardDict,
)
from app.modules.governance.quality import (
    evaluate_rule,
    validate_rule_definition,
)
from app.modules.governance.schemas import (
    QualityRuleCreate,
    QualityRuleUpdate,
    StandardDictCreate,
    StandardDictUpdate,
)


class GovernanceService:
    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def create_rule(self, payload: QualityRuleCreate) -> QualityRule:
        try:
            validate_rule_definition(payload.rule_type, payload.column_name, payload.config)
        except ValueError as exc:
            raise ApiError("invalid_rule", str(exc), status_code=400) from exc
        if self.db.scalar(select(QualityRule).where(QualityRule.name == payload.name)):
            raise ApiError("conflict", "质量规则名称已存在", status_code=409)
        rule = QualityRule(
            name=payload.name,
            table_name=payload.table_name,
            column_name=payload.column_name,
            rule_type=payload.rule_type,
            config=payload.config,
            threshold=payload.threshold,
            schedule_cron=payload.schedule_cron,
            owner=payload.owner,
            enabled=payload.enabled,
        )
        self.db.add(rule)
        self.db.commit()
        self.db.refresh(rule)
        return rule

    def get_rule(self, rule_id: str) -> QualityRule:
        try:
            key = uuid.UUID(rule_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的规则 ID", status_code=400) from exc
        rule = self.db.get(QualityRule, key)
        if rule is None:
            raise ApiError("not_found", "质量规则不存在", status_code=404)
        return rule

    def list_rules(self, limit: int, offset: int) -> tuple[list[QualityRule], int]:
        total = int(self.db.scalar(select(func.count()).select_from(QualityRule)) or 0)
        items = list(
            self.db.scalars(
                select(QualityRule).order_by(QualityRule.name).offset(offset).limit(limit)
            )
        )
        return items, total

    def update_rule(self, rule_id: str, payload: QualityRuleUpdate) -> QualityRule:
        rule = self.get_rule(rule_id)
        updates = payload.model_dump(exclude_unset=True)
        new_name = updates.get("name")
        if new_name and new_name != rule.name:
            existing = self.db.scalar(select(QualityRule).where(QualityRule.name == new_name))
            if existing:
                raise ApiError("conflict", "质量规则名称已存在", status_code=409)
        for key, value in updates.items():
            setattr(rule, key, value)
        try:
            validate_rule_definition(rule.rule_type, rule.column_name, rule.config or {})
        except ValueError as exc:
            self.db.rollback()
            raise ApiError("invalid_rule", str(exc), status_code=400) from exc
        self.db.commit()
        self.db.refresh(rule)
        return rule

    def delete_rule(self, rule_id: str) -> None:
        rule = self.get_rule(rule_id)
        self.db.delete(rule)
        self.db.commit()

    def run_rule(self, rule_id: str) -> QualityResult:
        rule = self.get_rule(rule_id)
        run = QualityRun(
            rule_id=rule.id,
            status="running",
            started_at=datetime.now(UTC),
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        try:
            outcome = evaluate_rule(rule, self.doris)
            run.status = "succeeded"
            run.passed = outcome.passed
            run.failed_rows = outcome.failed_rows
            run.sample = outcome.sample
        except Exception as exc:
            run.status = "failed"
            run.error = str(exc)
            outcome = None
        run.finished_at = datetime.now(UTC)

        result = QualityResult(
            rule_id=rule.id,
            run_id=run.id,
            stat_date=date.today(),
            passed=bool(outcome.passed) if outcome else False,
            metric_value=float(outcome.failed_rows) if outcome else None,
            threshold=rule.threshold,
            sample=outcome.sample if outcome else [],
        )
        self.db.add(result)
        self.db.commit()
        self.db.refresh(result)
        return result

    def list_results(self, limit: int, offset: int) -> tuple[list[QualityResult], int]:
        total = int(self.db.scalar(select(func.count()).select_from(QualityResult)) or 0)
        items = list(
            self.db.scalars(
                select(QualityResult)
                .order_by(QualityResult.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def create_dict(self, payload: StandardDictCreate) -> StandardDict:
        if self.db.scalar(select(StandardDict).where(StandardDict.code == payload.code)):
            raise ApiError("conflict", "字典编码已存在", status_code=409)
        item = StandardDict(
            code=payload.code,
            name=payload.name,
            description=payload.description,
        )
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def list_dicts(self) -> list[StandardDict]:
        return list(self.db.scalars(select(StandardDict).order_by(StandardDict.code)))

    def get_dict(self, dict_id: str) -> StandardDict:
        try:
            key = uuid.UUID(dict_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的字典 ID", status_code=400) from exc
        item = self.db.get(StandardDict, key)
        if item is None:
            raise ApiError("not_found", "数据标准字典不存在", status_code=404)
        return item

    def update_dict(self, dict_id: str, payload: StandardDictUpdate) -> StandardDict:
        item = self.get_dict(dict_id)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(item, key, value)
        self.db.commit()
        self.db.refresh(item)
        return item

    def delete_dict(self, dict_id: str) -> None:
        item = self.get_dict(dict_id)
        self.db.delete(item)
        self.db.commit()
