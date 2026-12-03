import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.catalog.models import DataSource
from app.modules.management.models import DataLake
from app.modules.management.schemas import DataLakeCreate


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
