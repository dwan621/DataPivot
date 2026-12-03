from __future__ import annotations

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import User
from app.modules.asset.models import DataAsset
from app.modules.catalog.models import ColumnAsset, TableAsset
from app.modules.governance.models import QualityRule
from app.modules.metrics.models import Metric
from app.modules.service_gateway.models import DataApi
from app.modules.workbench.models import Favorite
from app.modules.workbench.schemas import FavoriteCreate, SearchResult


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class WorkbenchService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---------- favorites ----------

    def list_favorites(self, user: User) -> list[Favorite]:
        return list(
            self.db.scalars(
                select(Favorite)
                .where(Favorite.user_id == user.id)
                .order_by(Favorite.created_at.desc())
            )
        )

    def add_favorite(self, user: User, payload: FavoriteCreate) -> Favorite:
        existing = self.db.scalar(
            select(Favorite).where(
                Favorite.user_id == user.id,
                Favorite.resource_type == payload.resource_type,
                Favorite.resource_id == payload.resource_id,
            )
        )
        if existing is not None:
            return existing
        favorite = Favorite(user_id=user.id, **payload.model_dump())
        self.db.add(favorite)
        self.db.commit()
        self.db.refresh(favorite)
        return favorite

    def delete_favorite(self, user: User, favorite_id: str) -> None:
        favorite = self.db.get(Favorite, _uuid(favorite_id, "收藏"))
        if favorite is None or favorite.user_id != user.id:
            raise ApiError("not_found", "收藏不存在", status_code=404)
        self.db.delete(favorite)
        self.db.commit()

    # ---------- global search ----------

    def search(self, keyword: str, limit: int = 5) -> list[SearchResult]:
        pattern = f"%{keyword}%"
        items: list[SearchResult] = []

        tables = self.db.scalars(
            select(TableAsset)
            .where(
                or_(
                    TableAsset.table_name.ilike(pattern),
                    TableAsset.description.ilike(pattern),
                )
            )
            .order_by(TableAsset.table_name)
            .limit(limit)
        )
        for table in tables:
            items.append(
                SearchResult(
                    type="table",
                    id=str(table.id),
                    title=table.table_name,
                    subtitle=table.description or table.layer,
                    route=f"/design/tables/{table.id}",
                )
            )

        columns = self.db.execute(
            select(ColumnAsset, TableAsset.id)
            .join(TableAsset, ColumnAsset.table_id == TableAsset.id)
            .where(ColumnAsset.column_name.ilike(pattern))
            .order_by(ColumnAsset.column_name)
            .limit(limit)
        )
        for column, table_id in columns:
            items.append(
                SearchResult(
                    type="column",
                    id=str(column.id),
                    title=column.column_name,
                    subtitle=f"字段 · {column.data_type}",
                    route=f"/design/tables/{table_id}",
                )
            )

        metrics = self.db.scalars(
            select(Metric)
            .where(or_(Metric.name.ilike(pattern), Metric.code.ilike(pattern)))
            .order_by(Metric.name)
            .limit(limit)
        )
        for metric in metrics:
            items.append(
                SearchResult(
                    type="metric",
                    id=str(metric.id),
                    title=metric.name,
                    subtitle=f"指标 · {metric.code}",
                    route="/assets/metrics",
                )
            )

        apis = self.db.scalars(
            select(DataApi)
            .where(or_(DataApi.name.ilike(pattern), DataApi.code.ilike(pattern)))
            .order_by(DataApi.name)
            .limit(limit)
        )
        for api in apis:
            items.append(
                SearchResult(
                    type="api",
                    id=str(api.id),
                    title=api.name,
                    subtitle=f"数据服务 · {api.code}",
                    route="/services/apis",
                )
            )

        assets = self.db.scalars(
            select(DataAsset)
            .where(or_(DataAsset.name.ilike(pattern), DataAsset.code.ilike(pattern)))
            .order_by(DataAsset.name)
            .limit(limit)
        )
        for asset in assets:
            items.append(
                SearchResult(
                    type="asset",
                    id=str(asset.id),
                    title=asset.name,
                    subtitle=f"数据资产 · {asset.asset_type}",
                    route=f"/assets/catalog?asset={asset.id}",
                )
            )

        rules = self.db.scalars(
            select(QualityRule)
            .where(QualityRule.name.ilike(pattern))
            .order_by(QualityRule.name)
            .limit(limit)
        )
        for rule in rules:
            items.append(
                SearchResult(
                    type="quality_rule",
                    id=str(rule.id),
                    title=rule.name,
                    subtitle="质量规则",
                    route="/quality/rule-library",
                )
            )

        return items
