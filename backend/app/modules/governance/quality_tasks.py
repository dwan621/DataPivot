from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.modules.governance.models import (
    QualityIssue,
    QualityIssueData,
    QualityRule,
    QualityRuleResult,
    QualityTask,
    QualityTaskRun,
    QualityWhitelist,
    SpecialTask,
)
from app.modules.governance.quality import evaluate_rule
from app.modules.governance.schemas import (
    QualityIssueCreate,
    QualityTaskCreate,
    SpecialTaskCreate,
)

QUALITY_TEMPLATES = [
    {"code": "regex", "name": "正则表达式", "scope": "field"},
    {"code": "date_range", "name": "日期范围", "scope": "field"},
    {"code": "enum", "name": "值域约束", "scope": "field"},
    {"code": "not_null", "name": "字段非空", "scope": "field"},
    {"code": "length", "name": "字段长度", "scope": "field"},
    {"code": "unique", "name": "记录唯一性", "scope": "field"},
    {"code": "row_count", "name": "表行数", "scope": "table"},
    {"code": "custom_sql", "name": "SQL 脚本", "scope": "table"},
    {"code": "cross_table_calc", "name": "两表计算一致", "scope": "cross_table"},
    {"code": "cross_table_field", "name": "两表字段一致", "scope": "cross_table"},
]


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class QualityTaskService:
    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def list_tasks(self) -> list[QualityTask]:
        return list(self.db.scalars(select(QualityTask).order_by(QualityTask.name)))

    def create_task(self, payload: QualityTaskCreate) -> QualityTask:
        if self.db.scalar(select(QualityTask).where(QualityTask.name == payload.name)):
            raise ApiError("conflict", "质量任务名称已存在", status_code=409)
        task = QualityTask(**payload.model_dump(), status="enabled")
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def set_status(self, task_id: str, enabled: bool) -> QualityTask:
        task = self.db.get(QualityTask, _uuid(task_id, "质量任务"))
        if task is None:
            raise ApiError("not_found", "质量任务不存在", status_code=404)
        task.status = "enabled" if enabled else "disabled"
        self.db.commit()
        self.db.refresh(task)
        return task

    def delete_task(self, task_id: str) -> None:
        task = self.db.get(QualityTask, _uuid(task_id, "质量任务"))
        if task is None:
            raise ApiError("not_found", "质量任务不存在", status_code=404)
        self.db.delete(task)
        self.db.commit()

    def run_task(self, task_id: str) -> QualityTaskRun:
        task = self.db.get(QualityTask, _uuid(task_id, "质量任务"))
        if task is None:
            raise ApiError("not_found", "质量任务不存在", status_code=404)
        rules = list(
            self.db.scalars(
                select(QualityRule).where(
                    QualityRule.table_name == task.table_name,
                    QualityRule.enabled.is_(True),
                )
            )
        )
        run = QualityTaskRun(
            task_id=task.id,
            status="running",
            started_at=datetime.now(UTC),
        )
        self.db.add(run)
        self.db.flush()
        passed = 0
        failed = 0
        rows_checked = 0
        for rule in rules:
            try:
                outcome = evaluate_rule(rule, self.doris)
                self.db.add(
                    QualityRuleResult(
                        task_run_id=run.id,
                        rule_id=rule.id,
                        passed=outcome.passed,
                        failed_rows=outcome.failed_rows,
                        total_rows=0,
                        sample=outcome.sample,
                    )
                )
                if outcome.passed:
                    passed += 1
                else:
                    failed += 1
                rows_checked += outcome.failed_rows
            except Exception as exc:  # noqa: BLE001 - rule boundary
                self.db.add(
                    QualityRuleResult(
                        task_run_id=run.id,
                        rule_id=rule.id,
                        passed=False,
                        failed_rows=0,
                        total_rows=0,
                        sample=[],
                        error=str(exc),
                    )
                )
                failed += 1
        run.status = "succeeded" if failed == 0 else "failed"
        run.passed_rules = passed
        run.failed_rules = failed
        run.rows_checked = rows_checked
        run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        return run

    def list_runs(self, task_id: str) -> list[QualityTaskRun]:
        return list(
            self.db.scalars(
                select(QualityTaskRun)
                .where(QualityTaskRun.task_id == _uuid(task_id, "质量任务"))
                .order_by(QualityTaskRun.created_at.desc())
            )
        )

    def get_run(self, run_id: str) -> QualityTaskRun:
        run = self.db.get(QualityTaskRun, _uuid(run_id, "质量任务实例"))
        if run is None:
            raise ApiError("not_found", "任务实例不存在", status_code=404)
        return run

    def list_run_results(self, run_id: str) -> list[QualityRuleResult]:
        return list(
            self.db.scalars(
                select(QualityRuleResult).where(
                    QualityRuleResult.task_run_id == _uuid(run_id, "质量任务实例")
                )
            )
        )

    # quality issues
    def list_issues(self) -> list[QualityIssue]:
        return list(self.db.scalars(select(QualityIssue).order_by(QualityIssue.created_at.desc())))

    def create_issue(self, payload: QualityIssueCreate) -> QualityIssue:
        if self.db.scalar(select(QualityIssue).where(QualityIssue.code == payload.code)):
            raise ApiError("conflict", "问题编码已存在", status_code=409)
        issue = QualityIssue(**payload.model_dump(), status="published", whitelist_status="none")
        self.db.add(issue)
        self.db.commit()
        self.db.refresh(issue)
        return issue

    def add_issue_data(
        self, issue_id: str, file_asset_id: uuid.UUID | None, rows: int, mismatched_rows: int
    ) -> QualityIssueData:
        issue = self.db.get(QualityIssue, _uuid(issue_id, "质检问题"))
        if issue is None:
            raise ApiError("not_found", "质检问题不存在", status_code=404)
        data = QualityIssueData(
            issue_id=issue.id,
            file_asset_id=file_asset_id,
            rows=rows,
            mismatched_rows=mismatched_rows,
            status="compared",
        )
        if mismatched_rows == 0:
            issue.status = "resolved"
        else:
            issue.status = "in_progress"
        self.db.add(data)
        self.db.commit()
        self.db.refresh(data)
        return data

    def request_whitelist(self, issue_id: str, reason: str) -> QualityWhitelist:
        issue = self.db.get(QualityIssue, _uuid(issue_id, "质检问题"))
        if issue is None:
            raise ApiError("not_found", "质检问题不存在", status_code=404)
        entry = QualityWhitelist(issue_id=issue.id, reason=reason, status="pending")
        issue.whitelist_status = "pending"
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def review_whitelist(self, whitelist_id: str, approved: bool) -> QualityWhitelist:
        entry = self.db.get(QualityWhitelist, _uuid(whitelist_id, "白名单"))
        if entry is None:
            raise ApiError("not_found", "白名单不存在", status_code=404)
        entry.status = "approved" if approved else "rejected"
        issue = self.db.get(QualityIssue, entry.issue_id)
        if issue is not None:
            issue.whitelist_status = entry.status
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def archive_issue(self, issue_id: str) -> QualityIssue:
        issue = self.db.get(QualityIssue, _uuid(issue_id, "质检问题"))
        if issue is None:
            raise ApiError("not_found", "质检问题不存在", status_code=404)
        issue.status = "archived"
        self.db.commit()
        self.db.refresh(issue)
        return issue

    # special tasks
    def list_special_tasks(self) -> list[SpecialTask]:
        return list(self.db.scalars(select(SpecialTask).order_by(SpecialTask.name)))

    def create_special_task(self, payload: SpecialTaskCreate) -> SpecialTask:
        if self.db.scalar(select(SpecialTask).where(SpecialTask.code == payload.code)):
            raise ApiError("conflict", "专项任务编码已存在", status_code=409)
        task = SpecialTask(**payload.model_dump(), status="published")
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task
