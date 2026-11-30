from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import create_engine, inspect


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
