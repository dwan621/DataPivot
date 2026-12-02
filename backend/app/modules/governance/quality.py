from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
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


RULE_TYPES = {
    "not_null",
    "unique",
    "range",
    "enum",
    "regex",
    "row_count",
    "freshness",
    "custom_sql",
}


def validate_rule_definition(
    rule_type: str, column_name: str | None, config: dict[str, Any]
) -> None:
    if rule_type not in RULE_TYPES:
        raise ValueError(f"不支持的质量规则类型: {rule_type}")
    if rule_type not in {"row_count", "custom_sql"} and not column_name:
        raise ValueError(f"{rule_type} 规则必须指定字段")
    if rule_type == "range" and (config.get("min") is None or config.get("max") is None):
        raise ValueError("range 规则必须配置 min 和 max")
    if rule_type == "enum" and not config.get("values"):
        raise ValueError("enum 规则必须配置 values")
    if rule_type == "regex" and not config.get("pattern"):
        raise ValueError("regex 规则必须配置 pattern")
    if rule_type == "custom_sql" and not config.get("sql"):
        raise ValueError("custom_sql 规则必须配置 sql")


def build_sample_sql(rule: QualityRule) -> str | None:
    table = _quote(rule.table_name)
    column = _quote(rule.column_name) if rule.column_name else None
    config = rule.config or {}
    if rule.rule_type == "not_null":
        condition = f"{column} IS NULL"
    elif rule.rule_type == "unique":
        condition = (
            f"{column} IN (SELECT {column} FROM {table} GROUP BY {column} HAVING COUNT(*) > 1)"
        )
    elif rule.rule_type == "range":
        condition = f"{column} < {config.get('min')} OR {column} > {config.get('max')}"
    elif rule.rule_type == "enum":
        values = ", ".join(_quote_literal(value) for value in config.get("values", []))
        condition = f"{column} NOT IN ({values})"
    elif rule.rule_type == "regex":
        condition = f"{column} NOT REGEXP {_quote_literal(config.get('pattern', ''))}"
    elif rule.rule_type == "freshness":
        hours = int(config.get("hours", 24))
        condition = f"{column} < NOW() - INTERVAL {hours} HOUR"
    else:
        return None
    return f"SELECT * FROM {table} WHERE {condition} LIMIT 5"


def build_rule_sql(rule: QualityRule) -> str:
    table = _quote(rule.table_name)
    column = _quote(rule.column_name) if rule.column_name else None
    config = rule.config or {}
    if rule.rule_type == "not_null":
        return f"SELECT COUNT(*) AS failed_rows FROM {table} WHERE {column} IS NULL"
    if rule.rule_type == "unique":
        return f"SELECT COUNT(*) - COUNT(DISTINCT {column}) AS failed_rows FROM {table}"
    if rule.rule_type == "range":
        minimum = config.get("min")
        maximum = config.get("max")
        return (
            f"SELECT COUNT(*) AS failed_rows FROM {table} "
            f"WHERE {column} < {minimum} OR {column} > {maximum}"
        )
    if rule.rule_type == "enum":
        values = ", ".join(_quote_literal(value) for value in config.get("values", []))
        return f"SELECT COUNT(*) AS failed_rows FROM {table} WHERE {column} NOT IN ({values})"
    if rule.rule_type == "regex":
        pattern = _quote_literal(config.get("pattern", ""))
        return f"SELECT COUNT(*) AS failed_rows FROM {table} WHERE {column} NOT REGEXP {pattern}"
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


def _json_safe(value: object) -> object:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def evaluate_rule(rule: QualityRule, doris: DorisClient) -> QualityOutcome:
    rows = doris.execute(build_rule_sql(rule))
    failed_rows = int(rows[0].get("failed_rows", 0)) if rows else 0
    sample: list[dict[str, Any]] = []
    sample_sql = build_sample_sql(rule)
    if failed_rows and sample_sql:
        sample = [
            {key: _json_safe(value) for key, value in row.items()}
            for row in doris.execute(sample_sql)[:5]
        ]
    return QualityOutcome(
        passed=failed_rows == 0,
        failed_rows=failed_rows,
        sample=sample,
    )
