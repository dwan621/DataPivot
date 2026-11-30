from __future__ import annotations

import sqlglot
from sqlglot import exp


class SqlGuardError(ValueError):
    pass


def _parse_single(sql: str) -> exp.Expr:
    try:
        statements = [statement for statement in sqlglot.parse(sql) if statement is not None]
    except Exception as exc:
        raise SqlGuardError(f"SQL 解析失败: {exc}") from exc
    if len(statements) != 1:
        raise SqlGuardError("只允许一条 SQL 语句")
    return statements[0]


def _table_names(expression: exp.Expr) -> set[str]:
    return {
        table.name.lower()
        for table in expression.find_all(exp.Table)
        if table.name
    }


def validate_readonly(sql: str, allowed_tables: set[str]) -> str:
    expression = _parse_single(sql)
    if not isinstance(expression, (exp.Select, exp.Union)):
        raise SqlGuardError("只允许 SELECT 查询")
    unknown = _table_names(expression) - {table.lower() for table in allowed_tables}
    if unknown:
        raise SqlGuardError(f"未授权的表: {', '.join(sorted(unknown))}")
    if expression.args.get("limit") is None:
        expression = expression.limit(200)
    return expression.sql(dialect="mysql")


def validate_etl(sql: str) -> str:
    expression = _parse_single(sql)
    if not isinstance(expression, exp.Insert):
        raise SqlGuardError("ETL 只允许 INSERT INTO ... SELECT")
    select = expression.args.get("expression")
    if not isinstance(select, exp.Select):
        raise SqlGuardError("ETL 只允许 INSERT INTO ... SELECT")
    return expression.sql(dialect="mysql")
