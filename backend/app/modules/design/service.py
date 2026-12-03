from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.modules.catalog.models import ColumnAsset, DataSource, TableAsset
from app.modules.design.models import (
    DesignModel,
    TableLayer,
    ThemeDomain,
    ThemeDomainLayer,
)
from app.modules.design.schemas import (
    InstantiateRequest,
    LayerCreate,
    ModelCreate,
    ModelUpdate,
    TableLayerCreate,
    ThemeDomainCreate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


def _doris_type(attribute: dict[str, Any]) -> str:
    data_type = str(attribute.get("data_type", "string")).lower()
    length = attribute.get("length")
    precision = attribute.get("precision")
    if data_type in {"int", "bigint", "long"}:
        return "BIGINT"
    if data_type in {"decimal", "float", "double"}:
        return f"DECIMAL({precision or 18}, 2)"
    if data_type == "date":
        return "DATE"
    if data_type in {"datetime", "timestamp"}:
        return "DATETIME"
    if data_type == "boolean":
        return "BOOLEAN"
    return f"VARCHAR({length or 255})"


def build_model_ddl(model: DesignModel) -> str:
    if not model.attributes:
        raise ApiError("empty_model", "模型没有属性", status_code=400)
    columns = []
    for attribute in model.attributes:
        code = str(attribute.get("code") or attribute.get("name") or "").strip()
        if not code:
            raise ApiError("invalid_attribute", "属性缺少编码", status_code=400)
        nullability = "NULL" if attribute.get("nullable", True) else "NOT NULL"
        columns.append(f"`{code}` {_doris_type(attribute)} {nullability}")
    table = model.table_name or model.code
    key = str(model.attributes[0].get("code") or model.attributes[0].get("name"))
    return (
        f"CREATE TABLE IF NOT EXISTS `{table}` (\n  "
        + ",\n  ".join(columns)
        + f"\n) ENGINE=OLAP\nDUPLICATE KEY(`{key}`)\n"
        + f"DISTRIBUTED BY HASH(`{key}`) BUCKETS 4"
    )


class DesignService:
    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def list_layers(self) -> list[ThemeDomainLayer]:
        return list(
            self.db.scalars(
                select(ThemeDomainLayer).order_by(ThemeDomainLayer.level)
            )
        )

    def create_layer(self, payload: LayerCreate) -> ThemeDomainLayer:
        if self.db.scalar(
            select(ThemeDomainLayer).where(ThemeDomainLayer.code == payload.code)
        ):
            raise ApiError("conflict", "分层编码已存在", status_code=409)
        layer = ThemeDomainLayer(**payload.model_dump())
        self.db.add(layer)
        self.db.commit()
        self.db.refresh(layer)
        return layer

    def delete_layer(self, layer_id: str) -> None:
        layer = self.db.get(ThemeDomainLayer, _uuid(layer_id, "主题域分层"))
        if layer is None:
            raise ApiError("not_found", "分层不存在", status_code=404)
        if layer.locked:
            raise ApiError("locked", "分层已锁定", status_code=409)
        self.db.delete(layer)
        self.db.commit()

    def list_domains(self) -> list[ThemeDomain]:
        return list(self.db.scalars(select(ThemeDomain).order_by(ThemeDomain.name)))

    def create_domain(self, payload: ThemeDomainCreate) -> ThemeDomain:
        if self.db.scalar(select(ThemeDomain).where(ThemeDomain.code == payload.code)):
            raise ApiError("conflict", "主题域编码已存在", status_code=409)
        domain = ThemeDomain(**payload.model_dump())
        self.db.add(domain)
        self.db.commit()
        self.db.refresh(domain)
        return domain

    def delete_domain(self, domain_id: str) -> None:
        domain = self.db.get(ThemeDomain, _uuid(domain_id, "主题域"))
        if domain is None:
            raise ApiError("not_found", "主题域不存在", status_code=404)
        children = int(
            self.db.scalar(
                select(func.count())
                .select_from(ThemeDomain)
                .where(ThemeDomain.parent_id == domain.id)
            )
            or 0
        )
        if children:
            raise ApiError("in_use", "存在下级主题域", status_code=409)
        self.db.delete(domain)
        self.db.commit()

    def list_table_layers(self) -> list[TableLayer]:
        return list(self.db.scalars(select(TableLayer).order_by(TableLayer.sort_order)))

    def create_table_layer(self, payload: TableLayerCreate) -> TableLayer:
        if self.db.scalar(select(TableLayer).where(TableLayer.code == payload.code)):
            raise ApiError("conflict", "表分层编码已存在", status_code=409)
        layer = TableLayer(**payload.model_dump())
        self.db.add(layer)
        self.db.commit()
        self.db.refresh(layer)
        return layer

    def delete_table_layer(self, layer_id: str) -> None:
        layer = self.db.get(TableLayer, _uuid(layer_id, "表分层"))
        if layer is None:
            raise ApiError("not_found", "表分层不存在", status_code=404)
        if layer.locked:
            raise ApiError("locked", "表分层已锁定", status_code=409)
        self.db.delete(layer)
        self.db.commit()

    def list_models(self, model_type: str | None) -> list[DesignModel]:
        stmt = select(DesignModel).order_by(DesignModel.name)
        if model_type:
            stmt = stmt.where(DesignModel.model_type == model_type)
        return list(self.db.scalars(stmt))

    def get_model(self, model_id: str) -> DesignModel:
        model = self.db.get(DesignModel, _uuid(model_id, "模型"))
        if model is None:
            raise ApiError("not_found", "模型不存在", status_code=404)
        return model

    def create_model(self, payload: ModelCreate) -> DesignModel:
        if self.db.scalar(select(DesignModel).where(DesignModel.code == payload.code)):
            raise ApiError("conflict", "模型编码已存在", status_code=409)
        model = DesignModel(**payload.model_dump(), status="draft")
        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)
        return model

    def update_model(self, model_id: str, payload: ModelUpdate) -> DesignModel:
        model = self.get_model(model_id)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(model, key, value)
        if model.model_type == "physical":
            model.ddl = build_model_ddl(model)
        self.db.commit()
        self.db.refresh(model)
        return model

    def delete_model(self, model_id: str) -> None:
        model = self.get_model(model_id)
        self.db.delete(model)
        self.db.commit()

    def instantiate(self, logical_id: str, payload: InstantiateRequest) -> DesignModel:
        logical = self.get_model(logical_id)
        if logical.model_type != "logical":
            raise ApiError("invalid_model", "只能实例化逻辑模型", status_code=400)
        if self.db.scalar(
            select(DesignModel).where(DesignModel.code == payload.code)
        ):
            raise ApiError("conflict", "物理模型编码已存在", status_code=409)
        physical = DesignModel(
            model_type="physical",
            name=payload.name,
            code=payload.code,
            source_model_id=logical.id,
            layer_id=payload.layer_id or logical.layer_id,
            data_lake_id=payload.data_lake_id or logical.data_lake_id,
            table_name=payload.table_name,
            description=logical.description,
            owner=logical.owner,
            version=payload.version,
            attributes=logical.attributes,
            indexes=logical.indexes,
            relations=logical.relations,
            status="draft",
        )
        physical.ddl = payload.ddl or build_model_ddl(physical)
        self.db.add(physical)
        self.db.commit()
        self.db.refresh(physical)
        return physical

    def execute(self, model_id: str) -> dict[str, object]:
        model = self.get_model(model_id)
        if model.model_type != "physical":
            raise ApiError("invalid_model", "只能执行物理模型", status_code=400)
        ddl = model.ddl or build_model_ddl(model)
        self.doris.execute(ddl)
        table_name = model.table_name or model.code
        registered = False
        datasource_id = None
        if model.data_lake_id is not None:
            from app.modules.management.models import DataLake

            lake = self.db.get(DataLake, model.data_lake_id)
            if lake is not None:
                datasource_id = lake.datasource_id
        if datasource_id is None:
            datasource_id = self.db.scalar(select(DataSource.id).limit(1))
        if datasource_id is not None:
            datasource = self.db.get(DataSource, datasource_id)
            layer_code = "ods"
            if model.layer_id is not None:
                layer = self.db.get(TableLayer, model.layer_id)
                if layer is not None:
                    layer_code = layer.code.lower()
            table = self.db.scalar(
                select(TableAsset).where(
                    TableAsset.datasource_id == datasource_id,
                    TableAsset.table_name == table_name,
                )
            )
            if table is None:
                table = TableAsset(
                    datasource_id=datasource_id,
                    database_name=datasource.database if datasource else "",
                    table_name=table_name,
                    layer=layer_code,
                    description=model.description,
                    owner=model.owner,
                    tags=[],
                )
                self.db.add(table)
                self.db.flush()
            else:
                table.layer = layer_code
                table.description = model.description
            existing = {
                column.column_name
                for column in self.db.scalars(
                    select(ColumnAsset).where(ColumnAsset.table_id == table.id)
                )
            }
            for index, attribute in enumerate(model.attributes):
                name = str(attribute.get("code") or attribute.get("name") or "")
                if not name or name in existing:
                    continue
                self.db.add(
                    ColumnAsset(
                        table_id=table.id,
                        column_name=name,
                        data_type=_doris_type(attribute),
                        description=attribute.get("description"),
                        nullable=bool(attribute.get("nullable", True)),
                        ordinal=index,
                    )
                )
            registered = True
        model.status = "executed"
        model.ddl = ddl
        self.db.commit()
        return {"table_name": table_name, "ddl": ddl, "registered": registered}

    def list_data_tables(
        self, keyword: str | None, layer: str | None, limit: int, offset: int
    ) -> tuple[list[TableAsset], int]:
        base = select(TableAsset)
        count = select(func.count()).select_from(TableAsset)
        if keyword:
            pattern = f"%{keyword}%"
            base = base.where(TableAsset.table_name.ilike(pattern))
            count = count.where(TableAsset.table_name.ilike(pattern))
        if layer:
            base = base.where(TableAsset.layer == layer)
            count = count.where(TableAsset.layer == layer)
        total = int(self.db.scalar(count) or 0)
        items = list(
            self.db.scalars(
                base.order_by(TableAsset.table_name).offset(offset).limit(limit)
            )
        )
        return items, total
