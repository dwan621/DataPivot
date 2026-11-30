from __future__ import annotations

from dataclasses import dataclass

import sqlglot
from sqlglot import exp


@dataclass(frozen=True)
class LineageEdge:
    source: str
    target: str
    edge_type: str = "table"


@dataclass(frozen=True)
class LineageResult:
    tables: list[str]
    edges: list[LineageEdge]


def _table_name(expression: exp.Expression) -> str | None:
    if isinstance(expression, exp.Table):
        return expression.name
    return None


def parse_lineage(sql: str) -> LineageResult:
    expression = sqlglot.parse_one(sql)
    cte_names = {
        cte.alias_or_name.lower()
        for cte in expression.find_all(exp.CTE)
        if cte.alias_or_name
    }
    target: str | None = None
    if isinstance(expression, exp.Insert):
        target = _table_name(expression.this)
        if target is None and isinstance(expression.this, exp.Schema):
            target = _table_name(expression.this.this)
    sources = {
        name
        for table in expression.find_all(exp.Table)
        if (name := _table_name(table)) and name.lower() not in cte_names
    }
    if target:
        sources.discard(target)
    tables = sorted(sources | ({target} if target else set()))
    edges = (
        [LineageEdge(source=source, target=target) for source in sorted(sources)]
        if target
        else []
    )
    return LineageResult(tables=tables, edges=edges)
