from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.ingestion.file_models import (
    FileAsset,
    FileImportRecord,
    FileImportTask,
)
from app.modules.ingestion.file_service import FileService
from app.modules.ingestion.schemas import FileImportTaskCreate


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class FileImportTaskService:
    def __init__(self, db: Session, file_service: FileService) -> None:
        self.db = db
        self.file_service = file_service

    def _get_task(self, task_id: str) -> FileImportTask:
        task = self.db.get(FileImportTask, _uuid(task_id, "导入任务"))
        if task is None:
            raise ApiError("not_found", "导入任务不存在", status_code=404)
        return task

    def _get_file(self, file_id: uuid.UUID) -> FileAsset:
        file = self.db.get(FileAsset, file_id)
        if file is None:
            raise ApiError("not_found", "文件不存在", status_code=404)
        return file

    def create_task(self, payload: FileImportTaskCreate) -> FileImportTask:
        if self.db.scalar(
            select(FileImportTask).where(FileImportTask.code == payload.code)
        ):
            raise ApiError("conflict", "导入任务编码已存在", status_code=409)
        self._get_file(payload.file_id)
        task = FileImportTask(
            name=payload.name,
            code=payload.code,
            target_table=payload.target_table,
            business_domain_id=payload.business_domain_id,
            mapping=payload.mapping,
            latest_file_id=payload.file_id,
            status="ready",
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def list_tasks(self, limit: int, offset: int) -> tuple[list[FileImportTask], int]:
        total = int(
            self.db.scalar(select(func.count()).select_from(FileImportTask)) or 0
        )
        items = list(
            self.db.scalars(
                select(FileImportTask)
                .order_by(FileImportTask.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def update_file(self, task_id: str, file_id: uuid.UUID) -> FileImportTask:
        task = self._get_task(task_id)
        self._get_file(file_id)
        task.latest_file_id = file_id
        task.status = "updated"
        self.db.commit()
        self.db.refresh(task)
        return task

    def import_task(self, task_id: str) -> FileImportRecord:
        task = self._get_task(task_id)
        if task.latest_file_id is None:
            raise ApiError("no_file", "导入任务没有文件", status_code=400)
        file = self._get_file(task.latest_file_id)
        version = (
            int(
                self.db.scalar(
                    select(func.count())
                    .select_from(FileImportRecord)
                    .where(FileImportRecord.task_id == task.id)
                )
                or 0
            )
            + 1
        )
        record = FileImportRecord(
            task_id=task.id,
            file_asset_id=file.id,
            version=version,
            status="running",
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        try:
            result = self.file_service.import_to_ods(
                str(file.id), task.mapping, task.target_table
            )
            record.status = "succeeded"
            record.rows_written = result.rows_written
            task.status = "active"
        except Exception as exc:  # noqa: BLE001 - import boundary
            record.status = "failed"
            record.error = str(exc)
            task.status = "failed"
        self.db.commit()
        self.db.refresh(record)
        return record

    def list_records(
        self, task_id: str, limit: int, offset: int
    ) -> tuple[list[FileImportRecord], int]:
        task = self._get_task(task_id)
        base = select(FileImportRecord).where(FileImportRecord.task_id == task.id)
        count = (
            select(func.count())
            .select_from(FileImportRecord)
            .where(FileImportRecord.task_id == task.id)
        )
        total = int(self.db.scalar(count) or 0)
        items = list(
            self.db.scalars(
                base.order_by(FileImportRecord.version.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def get_record_file(self, record_id: str) -> FileAsset:
        record = self.db.get(FileImportRecord, _uuid(record_id, "导入记录"))
        if record is None or record.file_asset_id is None:
            raise ApiError("not_found", "导入记录文件不存在", status_code=404)
        return self._get_file(record.file_asset_id)
