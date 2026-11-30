from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from sqlalchemy import create_engine, inspect, text


@dataclass(frozen=True)
class SourceColumnSpec:
    name: str
    dtype: str
    nullable: bool
    is_primary_key: bool


@dataclass(frozen=True)
class SourceTableSpec:
    name: str
    columns: list[SourceColumnSpec]


class MySqlIntrospector:
    def __init__(self, url: str) -> None:
        self.url = url

    def get_columns(self, table: str) -> list[SourceColumnSpec]:
        for spec in self.list_tables():
            if spec.name == table:
                return spec.columns
        raise ValueError(f"source table not found: {table}")

    def extract(
        self,
        table: str,
        columns: list[str],
        watermark_column: str | None = None,
        watermark_value: str | None = None,
        limit: int | None = None,
    ) -> Iterator[list[dict[str, Any]]]:
        engine = create_engine(self.url, pool_pre_ping=True)
        quoted = ", ".join(f"`{column}`" for column in columns)
        order_column = watermark_column or columns[0]
        base_sql = f"SELECT {quoted} FROM `{table}`"
        cursor_value: Any = watermark_value
        try:
            with engine.connect() as connection:
                while True:
                    conditions: list[str] = []
                    params: dict[str, Any] = {}
                    if watermark_column and cursor_value is not None:
                        conditions.append(f"`{watermark_column}` > :cursor")
                        params["cursor"] = cursor_value
                    elif not watermark_column and limit and cursor_value is not None:
                        conditions.append(f"`{order_column}` > :cursor")
                        params["cursor"] = cursor_value
                    sql = base_sql
                    if conditions:
                        sql += " WHERE " + " AND ".join(conditions)
                    sql += f" ORDER BY `{order_column}`"
                    if limit:
                        sql += " LIMIT :limit"
                        params["limit"] = limit
                    result = connection.execute(text(sql), params)
                    rows = [dict(row._mapping) for row in result]
                    if rows:
                        yield rows
                    if not limit or len(rows) < limit:
                        break
                    cursor_value = rows[-1][order_column]
                    if cursor_value is None:
                        break
        finally:
            engine.dispose()

    def list_tables(self) -> list[SourceTableSpec]:
        engine = create_engine(self.url, pool_pre_ping=True)
        try:
            inspector = inspect(engine)
            tables: list[SourceTableSpec] = []
            for table_name in inspector.get_table_names():
                primary_keys = set(
                    inspector.get_pk_constraint(table_name).get("constrained_columns") or []
                )
                columns = [
                    SourceColumnSpec(
                        name=column["name"],
                        dtype=str(column["type"]),
                        nullable=bool(column.get("nullable", True)),
                        is_primary_key=column["name"] in primary_keys,
                    )
                    for column in inspector.get_columns(table_name)
                ]
                tables.append(SourceTableSpec(name=table_name, columns=columns))
            return tables
        finally:
            engine.dispose()
