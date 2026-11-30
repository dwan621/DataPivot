from __future__ import annotations

import re
from datetime import date
from typing import Any

_SAFE_VALUE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]+$")


class MetricQueryError(ValueError):
    pass


def build_metric_sql(
    metric: Any,
    dimensions: list[str],
    filters: dict[str, str],
    start: date,
    end: date,
) -> tuple[str, dict[str, Any]]:
    allowed = {dimension.code for dimension in getattr(metric, "dimensions", [])}
    for dimension in dimensions:
        if dimension not in allowed:
            raise MetricQueryError(f"未知维度: {dimension}")
    for key, value in filters.items():
        if key not in allowed:
            raise MetricQueryError(f"未知过滤维度: {key}")
        if not _SAFE_VALUE.match(str(value)):
            raise MetricQueryError(f"非法过滤值: {value}")

    dimension_sql = ", ".join(dimensions) if dimensions else "stat_month"
    filter_sql = "".join(f" AND {key} = :filter_{key}" for key in filters)
    sql = metric.sql_template.replace("{{dimensions}}", dimension_sql)
    sql = sql.replace("{{filters}}", filter_sql)
    params: dict[str, Any] = {"start_month": start, "end_month": end}
    params.update({f"filter_{key}": value for key, value in filters.items()})
    return sql, params
