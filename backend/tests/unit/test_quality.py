from types import SimpleNamespace

from app.modules.governance.quality import build_rule_sql, evaluate_rule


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
