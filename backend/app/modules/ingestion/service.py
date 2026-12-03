from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.doris_ddl import OdsColumnSpec, build_ods_ddl
from app.integrations.mysql_source import SourceColumnSpec
from app.integrations.source import SourceIntrospector
from app.modules.catalog.lineage_service import LineageService
from app.modules.catalog.models import DataSource
from app.modules.catalog.service import build_introspector
from app.modules.ingestion.models import (
    IngestionRun,
    IngestionTask,
    IngestionWatermark,
)
from app.modules.ingestion.schemas import (
    BusinessDomainCreate,
    IngestionTaskCreate,
)
from app.modules.workflow.models import BusinessDomain

SourceFactory = Callable[[DataSource], SourceIntrospector]


def build_source(datasource: DataSource) -> SourceIntrospector:
    return build_introspector(datasource)


def _transform_value(value: object, operation: str | None) -> object:
    if value is None or operation is None:
        return value
    if operation == "trim":
        return str(value).strip()
    if operation == "int":
        return int(str(value))
    if operation == "float":
        return float(str(value))
    if operation == "date":
        return str(value)[:10]
    return value


def _partition_value(row: dict, columns: list[SourceColumnSpec]) -> str:
    for column in columns:
        if column.name.endswith(("_date", "_at")):
            value = row.get(column.name)
            if value is not None:
                return str(value)[:10]
    return datetime.now(UTC).date().isoformat()


class BusinessDomainService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_domains(self) -> list[BusinessDomain]:
        return list(
            self.db.scalars(select(BusinessDomain).order_by(BusinessDomain.name))
        )

    def create_domain(self, payload: BusinessDomainCreate) -> BusinessDomain:
        if self.db.scalar(
            select(BusinessDomain).where(BusinessDomain.code == payload.code)
        ):
            raise ApiError("conflict", "业务板块编码已存在", status_code=409)
        domain = BusinessDomain(
            name=payload.name,
            code=payload.code,
            description=payload.description,
            status="active",
        )
        self.db.add(domain)
        self.db.commit()
        self.db.refresh(domain)
        return domain

    def delete_domain(self, domain_id: str) -> None:
        try:
            key = uuid.UUID(domain_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的业务板块 ID", status_code=400) from exc
        domain = self.db.get(BusinessDomain, key)
        if domain is None:
            raise ApiError("not_found", "业务板块不存在", status_code=404)
        self.db.delete(domain)
        self.db.commit()


class IngestionService:
    def __init__(
        self,
        db: Session,
        source_factory: SourceFactory = build_source,
        doris: DorisClient | None = None,
        batch_size: int = 5000,
    ) -> None:
        self.db = db
        self.source_factory = source_factory
        self.doris = doris or DorisClient(get_settings())
        self.batch_size = batch_size

    def create_task(self, payload: IngestionTaskCreate) -> IngestionTask:
        try:
            datasource_id = uuid.UUID(payload.datasource_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的数据源 ID", status_code=400) from exc
        if self.db.get(DataSource, datasource_id) is None:
            raise ApiError("not_found", "数据源不存在", status_code=404)
        task = IngestionTask(
            name=payload.name,
            datasource_id=datasource_id,
            source_table=payload.source_table,
            target_table=payload.target_table,
            mode=payload.mode,
            watermark_column=payload.watermark_column,
            mapping=payload.mapping,
            transform=payload.transform,
            schedule_cron=payload.schedule_cron,
            status="active",
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def get_task(self, task_id: str) -> IngestionTask:
        try:
            key = uuid.UUID(task_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的任务 ID", status_code=400) from exc
        task = self.db.get(IngestionTask, key)
        if task is None:
            raise ApiError("not_found", "采集任务不存在", status_code=404)
        return task

    def list_tasks(self, limit: int, offset: int) -> tuple[list[IngestionTask], int]:
        total = int(self.db.scalar(select(func.count()).select_from(IngestionTask)) or 0)
        items = list(
            self.db.scalars(
                select(IngestionTask).order_by(IngestionTask.name).offset(offset).limit(limit)
            )
        )
        return items, total

    def list_runs(self, limit: int, offset: int) -> tuple[list[IngestionRun], int]:
        total = int(self.db.scalar(select(func.count()).select_from(IngestionRun)) or 0)
        items = list(
            self.db.scalars(
                select(IngestionRun)
                .order_by(IngestionRun.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def _watermark(self, task: IngestionTask) -> str | None:
        if not task.watermark_column:
            return None
        record = self.db.get(IngestionWatermark, task.id)
        return record.value if record else task.watermark_value

    def _set_watermark(self, task: IngestionTask, column: str, value: str) -> None:
        record = self.db.get(IngestionWatermark, task.id)
        if record is None:
            record = IngestionWatermark(task_id=task.id, column_name=column, value=value)
            self.db.add(record)
        else:
            record.column_name = column
            record.value = value
            record.updated_at = datetime.now(UTC)

    def _target_columns(
        self, columns: list[SourceColumnSpec], mapping: dict[str, str]
    ) -> list[tuple[str, SourceColumnSpec]]:
        return [(mapping.get(column.name, column.name), column) for column in columns]

    def _map_row(
        self,
        row: dict,
        columns: list[SourceColumnSpec],
        mapping: dict[str, str],
        transform: dict[str, str],
    ) -> dict:
        identity = {column.name: column.name for column in columns}
        effective = mapping or identity
        result = {}
        for target, source in effective.items():
            result[target] = _transform_value(row.get(source), transform.get(target))
        return result

    def run_task(self, task_id: str, triggered_by: str = "manual") -> IngestionRun:
        task = self.get_task(task_id)
        datasource = self.db.get(DataSource, task.datasource_id)
        if datasource is None:
            raise ApiError("not_found", "数据源不存在", status_code=404)

        run = IngestionRun(
            task_id=task.id,
            status="running",
            started_at=datetime.now(UTC),
            log_ref=f"triggered_by:{triggered_by}",
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        try:
            source = self.source_factory(datasource)
            columns = source.get_columns(task.source_table)
            targets = self._target_columns(columns, task.mapping)
            target_names = [target for target, _ in targets] + ["dt"]
            watermark_column = task.watermark_column if task.mode == "incremental" else None
            watermark_value = self._watermark(task) if watermark_column else None
            max_watermark = watermark_value

            rows_read = 0
            rows_written = 0
            table_ready = False
            for batch in source.extract(
                task.source_table,
                [column.name for column in columns],
                watermark_column,
                watermark_value,
                self.batch_size,
            ):
                if not batch:
                    continue
                if not table_ready:
                    if not self.doris.table_exists(task.target_table):
                        ddl = build_ods_ddl(
                            task.target_table,
                            [
                                OdsColumnSpec(target, spec.dtype, spec.nullable)
                                for target, spec in targets
                            ],
                        )
                        self.doris.create_table(ddl)
                    table_ready = True
                mapped = []
                for row in batch:
                    mapped_row = self._map_row(row, columns, task.mapping, task.transform)
                    mapped_row["dt"] = _partition_value(row, columns)
                    mapped.append(mapped_row)
                rows_written += self.doris.stream_load(task.target_table, mapped, target_names)
                rows_read += len(batch)
                if watermark_column:
                    latest = max(str(row[watermark_column]) for row in batch)
                    if max_watermark is None or latest > max_watermark:
                        max_watermark = latest

            run.rows_read = rows_read
            run.rows_written = rows_written
            run.status = "succeeded"
            run.finished_at = datetime.now(UTC)
            if watermark_column and max_watermark:
                self._set_watermark(task, watermark_column, max_watermark)
        except Exception as exc:
            run.status = "failed"
            run.error = str(exc)
            run.finished_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(run)
        if run.status == "succeeded":
            LineageService(self.db).record_edge(
                task.source_table, task.target_table, job_id=str(task.id)
            )
        return run
