import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.catalog.models import DataSource
from app.modules.management.models import DataLake, QualityArchiveConfig
from app.modules.management.schemas import (
    DataLakeCreate,
    QualityArchiveConfigUpdate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class DataLakeService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_lakes(self) -> list[DataLake]:
        return list(self.db.scalars(select(DataLake).order_by(DataLake.name)))

    def create_lake(self, payload: DataLakeCreate) -> DataLake:
        if self.db.scalar(select(DataLake).where(DataLake.name == payload.name)):
            raise ApiError("conflict", "数据湖名称已存在", status_code=409)
        if self.db.get(DataSource, payload.datasource_id) is None:
            raise ApiError("invalid_datasource", "数据源不存在", status_code=400)
        lake = DataLake(**payload.model_dump(), status="active")
        self.db.add(lake)
        self.db.commit()
        self.db.refresh(lake)
        return lake

    def delete_lake(self, lake_id: str) -> None:
        lake = self.db.get(DataLake, _uuid(lake_id, "数据湖"))
        if lake is None:
            raise ApiError("not_found", "数据湖不存在", status_code=404)
        self.db.delete(lake)
        self.db.commit()

    def get_archive_config(self) -> QualityArchiveConfig:
        config = self.db.scalar(select(QualityArchiveConfig).limit(1))
        if config is None:
            config = QualityArchiveConfig(
                table_prefix="dq_error", retention_days=90, enabled=False
            )
            self.db.add(config)
            self.db.commit()
            self.db.refresh(config)
        return config

    def update_archive_config(
        self, payload: QualityArchiveConfigUpdate
    ) -> QualityArchiveConfig:
        config = self.get_archive_config()
        updates = payload.model_dump(exclude_unset=True)
        if (
            "data_lake_id" in updates
            and updates["data_lake_id"] is not None
            and self.db.get(DataLake, updates["data_lake_id"]) is None
        ):
            raise ApiError("invalid_data_lake", "数据湖不存在", status_code=400)
        for key, value in updates.items():
            setattr(config, key, value)
        self.db.commit()
        self.db.refresh(config)
        return config
