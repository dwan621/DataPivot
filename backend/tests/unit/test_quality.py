from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.modules.governance.quality import (
    build_rule_sql,
    build_sample_sql,
    evaluate_rule,
    validate_rule_definition,
)


class FakeDoris:
    def execute(self, sql, params=None):
        if "COUNT" in sql.upper():
            return [{"failed_rows": 2}]
        return [{"project_id": "P1"}]


def _rule(rule_type="not_null"):
    return SimpleNamespace(
        rule_type=rule_type,
        table_name="dwd_project",
        column_name="project_id",
        config={},
    )


def test_not_null_rule_sql():
    sql = build_rule_sql(_rule())
    assert "IS NULL" in sql
    assert "project_id" in sql


def test_quality_rule_failure_records_sample():
    outcome = evaluate_rule(_rule(), FakeDoris())
    assert outcome.passed is False
    assert outcome.failed_rows == 2
    assert outcome.sample


def test_sample_sql_targets_failing_rows():
    sql = build_sample_sql(_rule("not_null"))
    assert sql is not None
    assert "IS NULL" in sql
    assert "LIMIT 5" in sql


def test_row_count_rule_has_no_sample_sql():
    assert build_sample_sql(_rule("row_count")) is None


def test_rule_validation_requires_column_and_config():
    with pytest.raises(ValueError):
        validate_rule_definition("range", None, {"min": 1, "max": 2})
    with pytest.raises(ValueError):
        validate_rule_definition("range", "amount", {})
    with pytest.raises(ValueError):
        validate_rule_definition("custom_sql", None, {})
    validate_rule_definition("row_count", None, {})
    validate_rule_definition("range", "amount", {"min": 0, "max": 10})


def test_quality_sample_is_json_safe():
    class DateDoris:
        def execute(self, sql, params=None):
            if "COUNT" in sql.upper():
                return [{"failed_rows": 1}]
            return [
                {
                    "project_id": "P1",
                    "stat_month": date(2026, 1, 1),
                    "amount": Decimal("12.50"),
                }
            ]

    outcome = evaluate_rule(_rule(), DateDoris())
    assert outcome.sample[0]["stat_month"] == "2026-01-01"
    assert outcome.sample[0]["amount"] == 12.5
