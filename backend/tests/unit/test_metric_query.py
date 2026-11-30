from datetime import date
from types import SimpleNamespace

import pytest

from app.modules.metrics.query import MetricQueryError, build_metric_sql


def _metric():
    return SimpleNamespace(
        code="collection_rate",
        sql_template=(
            "SELECT {{dimensions}}, SUM(received) AS value "
            "FROM dws_project_monthly "
            "WHERE stat_month BETWEEN :start_month AND :end_month {{filters}} "
            "GROUP BY {{dimensions}}"
        ),
        dimensions=[SimpleNamespace(code="region_code")],
    )


def test_metric_query_uses_semantic_dimensions():
    sql, params = build_metric_sql(
        _metric(), ["region_code"], {}, date(2026, 1, 1), date(2026, 3, 31)
    )
    assert "region_code" in sql
    assert ":start_month" in sql
    assert params["start_month"] == date(2026, 1, 1)


def test_metric_query_rejects_unknown_dimension():
    with pytest.raises(MetricQueryError):
        build_metric_sql(
            _metric(), ["region_code; DROP TABLE x"], {}, date(2026, 1, 1), date(2026, 3, 31)
        )


def test_metric_query_rejects_injection_filter():
    with pytest.raises(MetricQueryError):
        build_metric_sql(
            _metric(),
            ["region_code"],
            {"region_code": "x' OR 1=1 --"},
            date(2026, 1, 1),
            date(2026, 3, 31),
        )
