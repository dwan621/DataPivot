from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.doris_ddl import OdsColumnSpec, build_ods_ddl
from app.modules.catalog.models import DataSource
from app.modules.catalog.service import build_introspector
from app.modules.ingestion.service import _partition_value, _transform_value


class SyncRunner:
    """Execute a source→Doris sync from a workflow node config."""

    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def run_config(self, config: dict[str, Any]) -> tuple[int, int]:
        try:
            datasource_id = uuid.UUID(str(config.get("datasource_id", "")))
        except ValueError as exc:
            raise ApiError(
                "invalid_datasource", "无效的数据源 ID", status_code=400
            ) from exc
        datasource = self.db.get(DataSource, datasource_id)
        if datasource is None:
            raise ApiError("not_found", "数据源不存在", status_code=404)
        source_table = str(config.get("source_table", "")).strip()
        target_table = str(config.get("target_table", "")).strip()
        if not source_table or not target_table:
            raise ApiError(
                "invalid_node_config", "数据同步节点缺少源表或目标表", status_code=400
            )

        mapping = dict(config.get("mapping") or {})
        transform = dict(config.get("transform") or {})
        mode = str(config.get("mode", "full"))
        watermark_column = (
            config.get("watermark_column") if mode == "incremental" else None
        )
        watermark_value = config.get("watermark_value")
        batch_size = int(config.get("batch_size", 5000))

        source = build_introspector(datasource)
        columns = source.get_columns(source_table)
        targets = [
            (mapping.get(column.name, column.name), column) for column in columns
        ]
        target_names = [target for target, _ in targets] + ["dt"]

        if not self.doris.table_exists(target_table):
            ddl = build_ods_ddl(
                target_table,
                [
                    OdsColumnSpec(target, spec.dtype, spec.nullable)
                    for target, spec in targets
                ],
            )
            self.doris.create_table(ddl)

        rows_read = 0
        rows_written = 0
        effective_mapping = mapping or {
            column.name: column.name for column in columns
        }
        for batch in source.extract(
            source_table,
            [column.name for column in columns],
            watermark_column,
            watermark_value,
            batch_size,
        ):
            if not batch:
                continue
            mapped: list[dict[str, Any]] = []
            for row in batch:
                item: dict[str, Any] = {}
                for target, source_name in effective_mapping.items():
                    item[target] = _transform_value(
                        row.get(source_name), transform.get(target)
                    )
                item["dt"] = _partition_value(row, columns)
                mapped.append(item)
            rows_written += self.doris.stream_load(target_table, mapped, target_names)
            rows_read += len(batch)
        return rows_read, rows_written
