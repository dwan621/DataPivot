from collections.abc import Iterator
from typing import Any, Protocol

from app.integrations.mysql_source import SourceColumnSpec, SourceTableSpec


class SourceIntrospector(Protocol):
    def list_tables(self) -> list[SourceTableSpec]: ...

    def get_columns(self, table: str) -> list[SourceColumnSpec]: ...

    def extract(
        self,
        table: str,
        columns: list[str],
        watermark_column: str | None = None,
        watermark_value: str | None = None,
        limit: int | None = None,
    ) -> Iterator[list[dict[str, Any]]]: ...
