from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.integrations.doris import DorisClient
from app.integrations.sql_guard import validate_readonly
from app.modules.governance.models import QualityRule


@dataclass(frozen=True)
class QualityOutcome:
    passed: bool
    failed_rows: int
    sample: list[dict[str, Any]]


def _quote(identifier: str) -> str:
    return f"`{identifier}`"


def _quote_literal(value: object) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def build_rule_sql(rule: QualityRule) -> str:
    table = _quote(rule.table_name)
    column = _quote(rule.column_name) if rule.column_name else None
    config = rule.config or {}
    if rule.rule_type == "not_null":
        return f"SELECT COUNT(*) AS failed_rows FROM {table} WHERE {column} IS NULL"
    if rule.rule_type == "unique":
        return (
            f"SELECT COUNT(*) - COUNT(DISTINCT {column}) AS failed_rows "
            f"FROM {table}"
        )
    if rule.rule_type == "range":
        minimum = config.get("min")
        maximum = config.get("max")
        return (
            f"SELECT COUNT(*) AS failed_rows FROM {table} "
            f"WHERE {column} < {minimum} OR {column} > {maximum}"
        )
    if rule.rule_type == "enum":
        values = ", ".join(_quote_literal(value) for value in config.get("values", []))
        return (
            f"SELECT COUNT(*) AS failed_rows FROM {table} "
            f"WHERE {column} NOT IN ({values})"
        )
    if rule.rule_type == "regex":
        pattern = _quote_literal(config.get("pattern", ""))
        return (
            f"SELECT COUNT(*) AS failed_rows FROM {table} "
            f"WHERE {column} NOT REGEXP {pattern}"
        )
    if rule.rule_type == "row_count":
        return f"SELECT COUNT(*) AS failed_rows FROM {table}"
    if rule.rule_type == "freshness":
        hours = int(config.get("hours", 24))
        return (
            f"SELECT COUNT(*) AS failed_rows FROM {table} "
            f"WHERE {column} < NOW() - INTERVAL {hours} HOUR"
        )
    if rule.rule_type == "custom_sql":
        sql = str(config.get("sql", ""))
        return validate_readonly(sql, {rule.table_name})
    raise ValueError(f"unsupported quality rule type: {rule.rule_type}")


def evaluate_rule(rule: QualityRule, doris: DorisClient) -> QualityOutcome:
    rows = doris.execute(build_rule_sql(rule))
    failed_rows = int(rows[0].get("failed_rows", 0)) if rows else 0
    sample: list[dict[str, Any]] = []
    if failed_rows:
        sample = doris.execute(
            f"SELECT * FROM {_quote(rule.table_name)} LIMIT 5"
        )[:5]
    return QualityOutcome(
        passed=failed_rows == 0,
        failed_rows=failed_rows,
        sample=sample,
    )
