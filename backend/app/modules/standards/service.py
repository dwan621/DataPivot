from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.standards.models import (
    CodeTable,
    CodeTableCategory,
    CodeTableItem,
    DataElement,
    DataElementCategory,
    StandardNorm,
    StandardNormLink,
    WordRoot,
    WordRootCategory,
)
from app.modules.standards.schemas import (
    CategoryCreate,
    CategoryRead,
    CodeItemCreate,
    CodeTableCreate,
    ElementCreate,
    NormCreate,
    NormLinkCreate,
    WordRootCreate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


def _tree(items: list[Any], schema: Any) -> list[Any]:
    nodes = {item.id: schema.model_validate(item) for item in items}
    roots = []
    for item in items:
        node = nodes[item.id]
        if item.parent_id is not None and item.parent_id in nodes:
            nodes[item.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


def _without_description(values: dict) -> dict:
    return {key: value for key, value in values.items() if key != "description"}


class StandardsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_norms(self) -> list[StandardNorm]:
        return list(self.db.scalars(select(StandardNorm).order_by(StandardNorm.name)))

    def create_norm(self, payload: NormCreate) -> StandardNorm:
        if self.db.scalar(select(StandardNorm).where(StandardNorm.code == payload.code)):
            raise ApiError("conflict", "标准规范编码已存在", status_code=409)
        norm = StandardNorm(**payload.model_dump(), status="active")
        self.db.add(norm)
        self.db.commit()
        self.db.refresh(norm)
        return norm

    def update_norm(self, norm_id: str, payload: NormCreate) -> StandardNorm:
        norm = self.db.get(StandardNorm, _uuid(norm_id, "标准规范"))
        if norm is None:
            raise ApiError("not_found", "标准规范不存在", status_code=404)
        for key, value in payload.model_dump().items():
            setattr(norm, key, value)
        self.db.commit()
        self.db.refresh(norm)
        return norm

    def delete_norm(self, norm_id: str) -> None:
        norm = self.db.get(StandardNorm, _uuid(norm_id, "标准规范"))
        if norm is None:
            raise ApiError("not_found", "标准规范不存在", status_code=404)
        self.db.delete(norm)
        self.db.commit()

    def list_norm_links(self, norm_id: str) -> list[StandardNormLink]:
        return list(
            self.db.scalars(
                select(StandardNormLink).where(
                    StandardNormLink.norm_id == _uuid(norm_id, "标准规范")
                )
            )
        )

    def create_norm_link(self, norm_id: str, payload: NormLinkCreate) -> StandardNormLink:
        link = StandardNormLink(norm_id=_uuid(norm_id, "标准规范"), **payload.model_dump())
        self.db.add(link)
        self.db.commit()
        self.db.refresh(link)
        return link

    def delete_norm_link(self, link_id: str) -> None:
        link = self.db.get(StandardNormLink, _uuid(link_id, "关联"))
        if link is None:
            raise ApiError("not_found", "关联不存在", status_code=404)
        self.db.delete(link)
        self.db.commit()

    # data element categories
    def list_element_categories(self) -> list[DataElementCategory]:
        return list(
            self.db.scalars(
                select(DataElementCategory).order_by(
                    DataElementCategory.sort_order, DataElementCategory.name
                )
            )
        )

    def create_element_category(self, payload: CategoryCreate) -> DataElementCategory:
        if self.db.scalar(
            select(DataElementCategory).where(DataElementCategory.code == payload.code)
        ):
            raise ApiError("conflict", "分类编码已存在", status_code=409)
        category = DataElementCategory(**payload.model_dump())
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def delete_element_category(self, category_id: str) -> None:
        category = self.db.get(DataElementCategory, _uuid(category_id, "数据元分类"))
        if category is None:
            raise ApiError("not_found", "分类不存在", status_code=404)
        children = int(
            self.db.scalar(
                select(func.count())
                .select_from(DataElementCategory)
                .where(DataElementCategory.parent_id == category.id)
            )
            or 0
        )
        elements = int(
            self.db.scalar(
                select(func.count())
                .select_from(DataElement)
                .where(DataElement.category_id == category.id)
            )
            or 0
        )
        if children or elements:
            raise ApiError("in_use", "分类下存在子分类或数据元", status_code=409)
        self.db.delete(category)
        self.db.commit()

    # data elements
    def list_elements(self, element_type: str | None, category_id: str | None) -> list[DataElement]:
        stmt = select(DataElement).order_by(DataElement.name)
        if element_type:
            stmt = stmt.where(DataElement.element_type == element_type)
        if category_id:
            stmt = stmt.where(DataElement.category_id == _uuid(category_id, "数据元分类"))
        return list(self.db.scalars(stmt))

    def create_element(self, payload: ElementCreate) -> DataElement:
        if self.db.scalar(select(DataElement).where(DataElement.code == payload.code)):
            raise ApiError("conflict", "数据元编码已存在", status_code=409)
        element = DataElement(**payload.model_dump(), status="active")
        self.db.add(element)
        self.db.commit()
        self.db.refresh(element)
        return element

    def update_element(self, element_id: str, payload: ElementCreate) -> DataElement:
        element = self.db.get(DataElement, _uuid(element_id, "数据元"))
        if element is None:
            raise ApiError("not_found", "数据元不存在", status_code=404)
        for key, value in payload.model_dump().items():
            setattr(element, key, value)
        self.db.commit()
        self.db.refresh(element)
        return element

    def delete_element(self, element_id: str) -> None:
        element = self.db.get(DataElement, _uuid(element_id, "数据元"))
        if element is None:
            raise ApiError("not_found", "数据元不存在", status_code=404)
        self.db.delete(element)
        self.db.commit()

    # code tables
    def list_code_categories(self) -> list[CodeTableCategory]:
        return list(
            self.db.scalars(
                select(CodeTableCategory).order_by(
                    CodeTableCategory.sort_order, CodeTableCategory.name
                )
            )
        )

    def create_code_category(self, payload: CategoryCreate) -> CodeTableCategory:
        if self.db.scalar(select(CodeTableCategory).where(CodeTableCategory.code == payload.code)):
            raise ApiError("conflict", "码表目录编码已存在", status_code=409)
        category = CodeTableCategory(**_without_description(payload.model_dump()))
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def list_code_tables(self, category_id: str | None) -> list[CodeTable]:
        stmt = select(CodeTable).order_by(CodeTable.name)
        if category_id:
            stmt = stmt.where(CodeTable.category_id == _uuid(category_id, "码表目录"))
        return list(self.db.scalars(stmt))

    def create_code_table(self, payload: CodeTableCreate) -> CodeTable:
        if self.db.scalar(select(CodeTable).where(CodeTable.code == payload.code)):
            raise ApiError("conflict", "码表编码已存在", status_code=409)
        table = CodeTable(**payload.model_dump(), status="active")
        self.db.add(table)
        self.db.commit()
        self.db.refresh(table)
        return table

    def delete_code_table(self, table_id: str) -> None:
        table = self.db.get(CodeTable, _uuid(table_id, "码表"))
        if table is None:
            raise ApiError("not_found", "码表不存在", status_code=404)
        self.db.delete(table)
        self.db.commit()

    def list_code_items(self, table_id: str) -> list[CodeTableItem]:
        return list(
            self.db.scalars(
                select(CodeTableItem)
                .where(CodeTableItem.code_table_id == _uuid(table_id, "码表"))
                .order_by(CodeTableItem.sort_order, CodeTableItem.code)
            )
        )

    def create_code_item(self, table_id: str, payload: CodeItemCreate) -> CodeTableItem:
        item = CodeTableItem(code_table_id=_uuid(table_id, "码表"), **payload.model_dump())
        self.db.add(item)
        self.db.commit()
        self.db.refresh(item)
        return item

    def delete_code_item(self, item_id: str) -> None:
        item = self.db.get(CodeTableItem, _uuid(item_id, "代码项"))
        if item is None:
            raise ApiError("not_found", "代码项不存在", status_code=404)
        self.db.delete(item)
        self.db.commit()

    # word roots
    def list_word_categories(self) -> list[WordRootCategory]:
        return list(
            self.db.scalars(
                select(WordRootCategory).order_by(
                    WordRootCategory.sort_order, WordRootCategory.name
                )
            )
        )

    def create_word_category(self, payload: CategoryCreate) -> WordRootCategory:
        if self.db.scalar(select(WordRootCategory).where(WordRootCategory.code == payload.code)):
            raise ApiError("conflict", "词根目录编码已存在", status_code=409)
        category = WordRootCategory(**_without_description(payload.model_dump()))
        self.db.add(category)
        self.db.commit()
        self.db.refresh(category)
        return category

    def list_word_roots(self, category_id: str | None) -> list[WordRoot]:
        stmt = select(WordRoot).order_by(WordRoot.english_abbr)
        if category_id:
            stmt = stmt.where(WordRoot.category_id == _uuid(category_id, "词根目录"))
        return list(self.db.scalars(stmt))

    def create_word_root(self, payload: WordRootCreate) -> WordRoot:
        root = WordRoot(**payload.model_dump())
        self.db.add(root)
        self.db.commit()
        self.db.refresh(root)
        return root

    def delete_word_root(self, root_id: str) -> None:
        root = self.db.get(WordRoot, _uuid(root_id, "词根"))
        if root is None:
            raise ApiError("not_found", "词根不存在", status_code=404)
        self.db.delete(root)
        self.db.commit()

    def suggest(self, keyword: str) -> list[WordRoot]:
        text = keyword.strip()
        if not text:
            return []
        roots = list(self.db.scalars(select(WordRoot).order_by(WordRoot.english_abbr)))
        return [
            root
            for root in roots
            if any(text in name or name in text for name in (root.chinese_names or []))
        ][:10]

    def element_tree(self) -> list:
        return _tree(self.list_element_categories(), CategoryRead)

    def code_category_tree(self) -> list:
        return _tree(self.list_code_categories(), CategoryRead)

    def word_category_tree(self) -> list:
        return _tree(self.list_word_categories(), CategoryRead)
