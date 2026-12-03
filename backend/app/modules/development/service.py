from __future__ import annotations

import time
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.sql_guard import SqlGuardError, validate_readonly
from app.models import User
from app.modules.catalog.models import DataSource, TableAsset
from app.modules.design.models import DesignModel
from app.modules.development.models import (
    ExplorationRun,
    ResourceFile,
    ResourceFolder,
    UdfFunction,
)
from app.modules.development.schemas import (
    ExploreResult,
    FileCreate,
    FolderCreate,
    RealtimeDevCreate,
    UdfCreate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class DevelopmentService:
    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def list_folders(self) -> list[ResourceFolder]:
        return list(self.db.scalars(select(ResourceFolder).order_by(ResourceFolder.name)))

    def create_folder(self, payload: FolderCreate) -> ResourceFolder:
        folder = ResourceFolder(**payload.model_dump())
        self.db.add(folder)
        self.db.commit()
        self.db.refresh(folder)
        return folder

    def delete_folder(self, folder_id: str) -> None:
        folder = self.db.get(ResourceFolder, _uuid(folder_id, "资源目录"))
        if folder is None:
            raise ApiError("not_found", "资源目录不存在", status_code=404)
        self.db.delete(folder)
        self.db.commit()

    def list_files(self, folder_id: str | None) -> list[ResourceFile]:
        stmt = select(ResourceFile).order_by(ResourceFile.name)
        if folder_id:
            stmt = stmt.where(ResourceFile.folder_id == _uuid(folder_id, "资源目录"))
        return list(self.db.scalars(stmt))

    def create_file(self, payload: FileCreate) -> ResourceFile:
        file = ResourceFile(**payload.model_dump())
        self.db.add(file)
        self.db.commit()
        self.db.refresh(file)
        return file

    def delete_file(self, file_id: str) -> None:
        file = self.db.get(ResourceFile, _uuid(file_id, "脚本文件"))
        if file is None:
            raise ApiError("not_found", "脚本文件不存在", status_code=404)
        self.db.delete(file)
        self.db.commit()

    def list_udfs(self, folder_id: str | None) -> list[UdfFunction]:
        stmt = select(UdfFunction).order_by(UdfFunction.name)
        if folder_id:
            stmt = stmt.where(UdfFunction.folder_id == _uuid(folder_id, "UDF 目录"))
        return list(self.db.scalars(stmt))

    def create_udf(self, payload: UdfCreate) -> UdfFunction:
        udf = UdfFunction(**payload.model_dump(), status="active")
        self.db.add(udf)
        self.db.commit()
        self.db.refresh(udf)
        return udf

    def delete_udf(self, udf_id: str) -> None:
        udf = self.db.get(UdfFunction, _uuid(udf_id, "UDF"))
        if udf is None:
            raise ApiError("not_found", "UDF 不存在", status_code=404)
        self.db.delete(udf)
        self.db.commit()

    def explore(self, user: User, sql: str) -> ExploreResult:
        allowed = {table.table_name.lower() for table in self.db.scalars(select(TableAsset))}
        start = time.perf_counter()
        try:
            safe_sql = validate_readonly(sql, allowed)
            rows = self.doris.execute(safe_sql)
            elapsed = int((time.perf_counter() - start) * 1000)
            run = ExplorationRun(
                user_id=user.id,
                sql=safe_sql,
                status="succeeded",
                rows=len(rows),
                elapsed_ms=elapsed,
            )
            self.db.add(run)
            self.db.commit()
            self.db.refresh(run)
            columns = list(rows[0].keys()) if rows else []
            return ExploreResult(
                columns=columns,
                rows=[[row.get(column) for column in columns] for row in rows],
                elapsed_ms=elapsed,
                run_id=run.id,
            )
        except (SqlGuardError, Exception) as exc:
            elapsed = int((time.perf_counter() - start) * 1000)
            run = ExplorationRun(
                user_id=user.id,
                sql=sql,
                status="failed",
                rows=0,
                elapsed_ms=elapsed,
                error=str(exc),
            )
            self.db.add(run)
            self.db.commit()
            if isinstance(exc, SqlGuardError):
                raise ApiError("sql_guard", str(exc), status_code=400) from exc
            raise ApiError("query_failed", str(exc), status_code=400) from exc

    def list_explorations(self) -> list[ExplorationRun]:
        return list(
            self.db.scalars(select(ExplorationRun).order_by(ExplorationRun.created_at.desc()))
        )

    def create_realtime_view(self, payload: RealtimeDevCreate) -> DesignModel:
        if self.db.scalar(select(DesignModel).where(DesignModel.code == payload.code)):
            raise ApiError("conflict", "实时开发任务编码已存在", status_code=409)
        datasource = self.db.scalar(select(DataSource).limit(1))
        model = DesignModel(
            model_type="physical",
            name=payload.name,
            code=payload.code,
            table_name=payload.table_name,
            description=payload.description or "实时开发视图",
            status="view",
            version="v1",
            attributes=[],
            indexes=[],
            relations=[],
            ddl=f"CREATE VIEW `{payload.table_name}` AS SELECT 1",
        )
        self.db.add(model)
        if datasource is not None:
            table = TableAsset(
                datasource_id=datasource.id,
                database_name=datasource.database,
                table_name=payload.table_name,
                layer="app",
                description=payload.description or "实时开发视图",
                tags=["view"],
            )
            self.db.add(table)
        self.db.commit()
        self.db.refresh(model)
        return model

    def list_realtime_views(self) -> list[DesignModel]:
        return list(self.db.scalars(select(DesignModel).where(DesignModel.status == "view")))

    def delete_realtime_view(self, model_id: str) -> None:
        model = self.db.get(DesignModel, _uuid(model_id, "实时开发任务"))
        if model is None:
            raise ApiError("not_found", "实时开发任务不存在", status_code=404)
        if model.table_name:
            table = self.db.scalar(
                select(TableAsset).where(TableAsset.table_name == model.table_name)
            )
            if table is not None:
                self.db.delete(table)
        self.db.delete(model)
        self.db.commit()
