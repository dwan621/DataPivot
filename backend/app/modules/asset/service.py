from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.asset.models import AssetDirectory, DataAsset
from app.modules.asset.schemas import (
    AssetCreate,
    AssetUpdate,
    DirectoryCreate,
    DirectoryUpdate,
)
from app.modules.org.models import Department


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class AssetService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---------- directories ----------

    def list_directories(self) -> list[AssetDirectory]:
        return list(
            self.db.scalars(
                select(AssetDirectory).order_by(
                    AssetDirectory.sort_order, AssetDirectory.name
                )
            )
        )

    def get_directory(self, directory_id: str) -> AssetDirectory:
        directory = self.db.get(AssetDirectory, _uuid(directory_id, "资产目录"))
        if directory is None:
            raise ApiError("not_found", "资产目录不存在", status_code=404)
        return directory

    def create_directory(self, payload: DirectoryCreate) -> AssetDirectory:
        if self.db.scalar(
            select(AssetDirectory).where(AssetDirectory.code == payload.code)
        ):
            raise ApiError("conflict", "资产目录编码已存在", status_code=409)
        if payload.parent_id is not None and self.db.get(
            AssetDirectory, payload.parent_id
        ) is None:
            raise ApiError("invalid_parent", "上级目录不存在", status_code=400)
        directory = AssetDirectory(**payload.model_dump())
        self.db.add(directory)
        self.db.commit()
        self.db.refresh(directory)
        return directory

    def update_directory(
        self, directory_id: str, payload: DirectoryUpdate
    ) -> AssetDirectory:
        directory = self.get_directory(directory_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "code" in updates
            and updates["code"] != directory.code
            and self.db.scalar(
                select(AssetDirectory).where(AssetDirectory.code == updates["code"])
            )
        ):
            raise ApiError("conflict", "资产目录编码已存在", status_code=409)
        for key, value in updates.items():
            setattr(directory, key, value)
        self.db.commit()
        self.db.refresh(directory)
        return directory

    def delete_directory(self, directory_id: str) -> None:
        directory = self.get_directory(directory_id)
        children = int(
            self.db.scalar(
                select(func.count())
                .select_from(AssetDirectory)
                .where(AssetDirectory.parent_id == directory.id)
            )
            or 0
        )
        if children:
            raise ApiError("has_children", "存在下级目录，不能删除", status_code=409)
        assets = int(
            self.db.scalar(
                select(func.count())
                .select_from(DataAsset)
                .where(DataAsset.directory_id == directory.id)
            )
            or 0
        )
        if assets:
            raise ApiError("has_assets", "目录下存在资产，不能删除", status_code=409)
        self.db.delete(directory)
        self.db.commit()

    # ---------- assets ----------

    def list_assets(
        self,
        directory_id: uuid.UUID | None,
        asset_type: str | None,
        keyword: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[DataAsset], int]:
        base = select(DataAsset)
        count = select(func.count()).select_from(DataAsset)
        if directory_id is not None:
            base = base.where(DataAsset.directory_id == directory_id)
            count = count.where(DataAsset.directory_id == directory_id)
        if asset_type:
            base = base.where(DataAsset.asset_type == asset_type)
            count = count.where(DataAsset.asset_type == asset_type)
        if keyword:
            pattern = f"%{keyword}%"
            condition = DataAsset.name.ilike(pattern) | DataAsset.code.ilike(pattern)
            base = base.where(condition)
            count = count.where(condition)
        total = int(self.db.scalar(count) or 0)
        items = list(
            self.db.scalars(
                base.order_by(DataAsset.created_at.desc()).offset(offset).limit(limit)
            )
        )
        return items, total

    def get_asset(self, asset_id: str) -> DataAsset:
        asset = self.db.get(DataAsset, _uuid(asset_id, "资产"))
        if asset is None:
            raise ApiError("not_found", "资产不存在", status_code=404)
        return asset

    def create_asset(self, payload: AssetCreate) -> DataAsset:
        if self.db.scalar(select(DataAsset).where(DataAsset.code == payload.code)):
            raise ApiError("conflict", "资产编码已存在", status_code=409)
        directory = self.db.get(AssetDirectory, payload.directory_id)
        if directory is None:
            raise ApiError("invalid_directory", "资产目录不存在", status_code=400)
        if payload.department_id is not None and self.db.get(
            Department, payload.department_id
        ) is None:
            raise ApiError("invalid_department", "部门不存在", status_code=400)
        asset = DataAsset(
            **payload.model_dump(),
            status="published",
            published_at=datetime.now(UTC),
        )
        self.db.add(asset)
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def update_asset(self, asset_id: str, payload: AssetUpdate) -> DataAsset:
        asset = self.get_asset(asset_id)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(asset, key, value)
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def offline_asset(self, asset_id: str) -> DataAsset:
        asset = self.get_asset(asset_id)
        asset.status = "offline"
        self.db.commit()
        self.db.refresh(asset)
        return asset

    def delete_asset(self, asset_id: str) -> None:
        asset = self.get_asset(asset_id)
        self.db.delete(asset)
        self.db.commit()
