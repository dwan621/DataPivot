from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.metamodel.models import (
    Metamodel,
    MetamodelPackage,
    MetamodelRelation,
)
from app.modules.metamodel.schemas import (
    MetamodelCreate,
    MetamodelUpdate,
    PackageCreate,
    PackageUpdate,
    RelationCreate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class MetamodelService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_packages(self) -> list[MetamodelPackage]:
        return list(
            self.db.scalars(
                select(MetamodelPackage).order_by(
                    MetamodelPackage.sort_order, MetamodelPackage.name
                )
            )
        )

    def create_package(self, payload: PackageCreate) -> MetamodelPackage:
        if self.db.scalar(
            select(MetamodelPackage).where(MetamodelPackage.code == payload.code)
        ):
            raise ApiError("conflict", "包编码已存在", status_code=409)
        if payload.parent_id is not None and self.db.get(
            MetamodelPackage, payload.parent_id
        ) is None:
            raise ApiError("invalid_parent", "上级包不存在", status_code=400)
        package = MetamodelPackage(**payload.model_dump())
        self.db.add(package)
        self.db.commit()
        self.db.refresh(package)
        return package

    def update_package(
        self, package_id: str, payload: PackageUpdate
    ) -> MetamodelPackage:
        package = self.db.get(MetamodelPackage, _uuid(package_id, "包"))
        if package is None:
            raise ApiError("not_found", "包不存在", status_code=404)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "code" in updates
            and updates["code"] != package.code
            and self.db.scalar(
                select(MetamodelPackage).where(
                    MetamodelPackage.code == updates["code"]
                )
            )
        ):
            raise ApiError("conflict", "包编码已存在", status_code=409)
        for key, value in updates.items():
            setattr(package, key, value)
        self.db.commit()
        self.db.refresh(package)
        return package

    def delete_package(self, package_id: str) -> None:
        package = self.db.get(MetamodelPackage, _uuid(package_id, "包"))
        if package is None:
            raise ApiError("not_found", "包不存在", status_code=404)
        children = int(
            self.db.scalar(
                select(func.count())
                .select_from(MetamodelPackage)
                .where(MetamodelPackage.parent_id == package.id)
            )
            or 0
        )
        models = int(
            self.db.scalar(
                select(func.count())
                .select_from(Metamodel)
                .where(Metamodel.package_id == package.id)
            )
            or 0
        )
        if children or models:
            raise ApiError("in_use", "包下存在子包或元模型", status_code=409)
        self.db.delete(package)
        self.db.commit()

    def list_metamodels(self, package_id: str | None) -> list[Metamodel]:
        stmt = select(Metamodel).order_by(Metamodel.name)
        if package_id:
            stmt = stmt.where(Metamodel.package_id == _uuid(package_id, "包"))
        return list(self.db.scalars(stmt))

    def create_metamodel(self, payload: MetamodelCreate) -> Metamodel:
        if self.db.scalar(select(Metamodel).where(Metamodel.code == payload.code)):
            raise ApiError("conflict", "元模型编码已存在", status_code=409)
        if self.db.get(MetamodelPackage, payload.package_id) is None:
            raise ApiError("invalid_package", "包不存在", status_code=400)
        model = Metamodel(**payload.model_dump())
        self.db.add(model)
        self.db.commit()
        self.db.refresh(model)
        return model

    def update_metamodel(
        self, model_id: str, payload: MetamodelUpdate
    ) -> Metamodel:
        model = self.db.get(Metamodel, _uuid(model_id, "元模型"))
        if model is None:
            raise ApiError("not_found", "元模型不存在", status_code=404)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "code" in updates
            and updates["code"] != model.code
            and self.db.scalar(select(Metamodel).where(Metamodel.code == updates["code"]))
        ):
            raise ApiError("conflict", "元模型编码已存在", status_code=409)
        for key, value in updates.items():
            setattr(model, key, value)
        self.db.commit()
        self.db.refresh(model)
        return model

    def delete_metamodel(self, model_id: str) -> None:
        model = self.db.get(Metamodel, _uuid(model_id, "元模型"))
        if model is None:
            raise ApiError("not_found", "元模型不存在", status_code=404)
        relations = int(
            self.db.scalar(
                select(func.count())
                .select_from(MetamodelRelation)
                .where(
                    (MetamodelRelation.metamodel_id == model.id)
                    | (MetamodelRelation.target_metamodel_id == model.id)
                )
            )
            or 0
        )
        if relations:
            raise ApiError("in_use", "元模型存在关系，不能删除", status_code=409)
        self.db.delete(model)
        self.db.commit()

    def list_relations(self, model_id: str) -> list[MetamodelRelation]:
        model = self.db.get(Metamodel, _uuid(model_id, "元模型"))
        if model is None:
            raise ApiError("not_found", "元模型不存在", status_code=404)
        return list(
            self.db.scalars(
                select(MetamodelRelation).where(
                    MetamodelRelation.metamodel_id == model.id
                )
            )
        )

    def create_relation(
        self, model_id: str, payload: RelationCreate
    ) -> MetamodelRelation:
        model = self.db.get(Metamodel, _uuid(model_id, "元模型"))
        if model is None:
            raise ApiError("not_found", "元模型不存在", status_code=404)
        if self.db.get(Metamodel, payload.target_metamodel_id) is None:
            raise ApiError("invalid_target", "目标元模型不存在", status_code=400)
        relation = MetamodelRelation(metamodel_id=model.id, **payload.model_dump())
        self.db.add(relation)
        self.db.commit()
        self.db.refresh(relation)
        return relation

    def delete_relation(self, relation_id: str) -> None:
        relation = self.db.get(MetamodelRelation, _uuid(relation_id, "关系"))
        if relation is None:
            raise ApiError("not_found", "关系不存在", status_code=404)
        self.db.delete(relation)
        self.db.commit()
