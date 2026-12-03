from __future__ import annotations

import uuid
from collections.abc import Callable
from urllib.parse import quote_plus

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.mysql_source import MySqlIntrospector, SourceTableSpec
from app.integrations.postgres_source import PostgresIntrospector
from app.integrations.source import SourceIntrospector
from app.modules.catalog.models import ColumnAsset, DataSource, TableAsset
from app.modules.catalog.schemas import (
    DataSourceCreate,
    DataSourceUpdate,
    SyncResult,
    TableUpdate,
)
from app.security.secrets import decrypt_secret, encrypt_secret

IntrospectorFactory = Callable[[DataSource], SourceIntrospector]


def build_introspector(datasource: DataSource) -> SourceIntrospector:
    password = quote_plus(decrypt_secret(datasource.password_enc))
    username = quote_plus(datasource.username)
    if datasource.type == "postgresql":
        url = (
            f"postgresql+psycopg://{username}:{password}"
            f"@{datasource.host}:{datasource.port}/{datasource.database}"
        )
        return PostgresIntrospector(url)
    if datasource.type == "mysql":
        url = (
            f"mysql+pymysql://{username}:{password}"
            f"@{datasource.host}:{datasource.port}/{datasource.database}"
        )
        return MySqlIntrospector(url)
    raise ApiError("unsupported_source", "该数据源类型演示未接入", status_code=400)


def _layer_for(table_name: str) -> str:
    for prefix, layer in (
        ("ods_", "ods"),
        ("dim_", "dwd"),
        ("fact_", "dwd"),
        ("dws_", "dws"),
        ("dwm_", "dwm"),
        ("app_", "app"),
        ("ads_", "app"),
    ):
        if table_name.startswith(prefix):
            return layer
    return "ods"


class CatalogService:
    def __init__(
        self,
        db: Session,
        introspector_factory: IntrospectorFactory = build_introspector,
    ) -> None:
        self.db = db
        self.introspector_factory = introspector_factory

    def create_datasource(self, payload: DataSourceCreate) -> DataSource:
        if self.db.scalar(select(DataSource).where(DataSource.name == payload.name)):
            raise ApiError("conflict", "数据源名称已存在", status_code=status.HTTP_409_CONFLICT)
        datasource = DataSource(
            name=payload.name,
            type=payload.type,
            host=payload.host,
            port=payload.port,
            database=payload.database,
            username=payload.username,
            password_enc=encrypt_secret(payload.password),
            options=payload.options,
            status="active",
        )
        self.db.add(datasource)
        self.db.commit()
        self.db.refresh(datasource)
        return datasource

    def list_datasources(self) -> list[DataSource]:
        return list(self.db.scalars(select(DataSource).order_by(DataSource.name)))

    def get_datasource(self, datasource_id: str) -> DataSource:
        try:
            key = uuid.UUID(datasource_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的数据源 ID", status_code=400) from exc
        datasource = self.db.get(DataSource, key)
        if datasource is None:
            raise ApiError("not_found", "数据源不存在", status_code=404)
        return datasource

    def update_datasource(
        self, datasource_id: str, payload: DataSourceUpdate
    ) -> DataSource:
        datasource = self.get_datasource(datasource_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "name" in updates
            and updates["name"] != datasource.name
            and self.db.scalar(
                select(DataSource).where(DataSource.name == updates["name"])
            )
        ):
            raise ApiError("conflict", "数据源名称已存在", status_code=409)
        password = updates.pop("password", None)
        for key, value in updates.items():
            setattr(datasource, key, value)
        if password:
            datasource.password_enc = encrypt_secret(password)
        self.db.commit()
        self.db.refresh(datasource)
        return datasource

    def delete_datasource(self, datasource_id: str) -> None:
        datasource = self.get_datasource(datasource_id)
        from app.modules.ingestion.models import IngestionTask
        from app.modules.management.models import DataLake

        tasks = int(
            self.db.scalar(
                select(func.count())
                .select_from(IngestionTask)
                .where(IngestionTask.datasource_id == datasource.id)
            )
            or 0
        )
        lakes = int(
            self.db.scalar(
                select(func.count())
                .select_from(DataLake)
                .where(DataLake.datasource_id == datasource.id)
            )
            or 0
        )
        if tasks or lakes:
            raise ApiError(
                "in_use", "数据源已被任务或数据湖引用，不能删除", status_code=409
            )
        self.db.delete(datasource)
        self.db.commit()

    def test_connection(self, datasource_id: str) -> bool:
        datasource = self.get_datasource(datasource_id)
        self.introspector_factory(datasource).list_tables()
        return True

    def sync_datasource(self, datasource_id: str) -> SyncResult:
        datasource = self.get_datasource(datasource_id)
        tables: list[SourceTableSpec] = self.introspector_factory(datasource).list_tables()
        column_total = 0
        for spec in tables:
            asset = self.db.scalar(
                select(TableAsset).where(
                    TableAsset.datasource_id == datasource.id,
                    TableAsset.table_name == spec.name,
                )
            )
            if asset is None:
                asset = TableAsset(
                    datasource_id=datasource.id,
                    database_name=datasource.database,
                    table_name=spec.name,
                    layer=_layer_for(spec.name),
                    owner=f"source:{datasource.name}",
                    tags=[],
                    status="active",
                )
                self.db.add(asset)
                self.db.flush()
            else:
                asset.database_name = datasource.database
                asset.status = "active"
            for ordinal, column in enumerate(spec.columns):
                existing = self.db.scalar(
                    select(ColumnAsset).where(
                        ColumnAsset.table_id == asset.id,
                        ColumnAsset.column_name == column.name,
                    )
                )
                if existing is None:
                    self.db.add(
                        ColumnAsset(
                            table_id=asset.id,
                            column_name=column.name,
                            data_type=column.dtype,
                            nullable=column.nullable,
                            ordinal=ordinal,
                        )
                    )
                else:
                    existing.data_type = column.dtype
                    existing.nullable = column.nullable
                    existing.ordinal = ordinal
                column_total += 1
        self.db.commit()
        return SyncResult(tables=len(tables), columns=column_total)

    def list_tables(
        self,
        q: str | None,
        limit: int,
        offset: int,
        layer: str | None = None,
        owner: str | None = None,
    ) -> tuple[list[TableAsset], int]:
        query = select(TableAsset)
        if q:
            query = query.where(TableAsset.table_name.ilike(f"%{q}%"))
        if layer:
            query = query.where(TableAsset.layer == layer)
        if owner:
            query = query.where(TableAsset.owner == owner)
        total = int(self.db.scalar(select(func.count()).select_from(query.subquery())) or 0)
        items = list(
            self.db.scalars(query.order_by(TableAsset.table_name).offset(offset).limit(limit))
        )
        return items, total

    def get_table(self, table_id: str) -> tuple[TableAsset, list[ColumnAsset]]:
        try:
            key = uuid.UUID(table_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的表 ID", status_code=400) from exc
        table = self.db.get(TableAsset, key)
        if table is None:
            raise ApiError("not_found", "表资产不存在", status_code=404)
        columns = list(
            self.db.scalars(
                select(ColumnAsset)
                .where(ColumnAsset.table_id == table.id)
                .order_by(ColumnAsset.ordinal)
            )
        )
        return table, columns

    def search(self, q: str, limit: int = 20) -> list[TableAsset]:
        return list(
            self.db.scalars(
                select(TableAsset)
                .where(TableAsset.table_name.ilike(f"%{q}%"))
                .order_by(TableAsset.table_name)
                .limit(limit)
            )
        )

    def update_table_asset(self, table_id: str, payload: TableUpdate) -> TableAsset:
        try:
            key = uuid.UUID(table_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的表 ID", status_code=400) from exc
        table = self.db.get(TableAsset, key)
        if table is None:
            raise ApiError("not_found", "数据表不存在", status_code=404)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(table, field, value)
        self.db.commit()
        self.db.refresh(table)
        return table
