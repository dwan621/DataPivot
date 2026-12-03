from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Role
from app.modules.org.models import Department, FunctionResource
from app.modules.org.schemas import (
    DepartmentCreate,
    DepartmentUpdate,
    FunctionResourceCreate,
    FunctionResourceUpdate,
)


def _uuid(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class OrgService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---------- departments ----------

    def list_departments(self) -> list[Department]:
        return list(
            self.db.scalars(
                select(Department).order_by(Department.sort_order, Department.name)
            )
        )

    def get_department(self, department_id: str) -> Department:
        department = self.db.get(Department, _uuid(department_id, "部门"))
        if department is None:
            raise ApiError("not_found", "部门不存在", status_code=404)
        return department

    def create_department(self, payload: DepartmentCreate) -> Department:
        if self.db.scalar(select(Department).where(Department.code == payload.code)):
            raise ApiError("conflict", "部门编码已存在", status_code=409)
        parent = None
        if payload.parent_id is not None:
            parent = self.db.get(Department, payload.parent_id)
            if parent is None:
                raise ApiError("invalid_parent", "上级部门不存在", status_code=400)
        department = Department(
            name=payload.name,
            code=payload.code,
            parent_id=payload.parent_id,
            path="",
            sort_order=payload.sort_order,
            description=payload.description,
            status=payload.status,
        )
        self.db.add(department)
        self.db.flush()
        department.path = self._department_path(department, parent)
        self.db.commit()
        self.db.refresh(department)
        return department

    def update_department(
        self, department_id: str, payload: DepartmentUpdate
    ) -> Department:
        department = self.get_department(department_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "code" in updates
            and updates["code"] != department.code
            and self.db.scalar(
                select(Department).where(Department.code == updates["code"])
            )
        ):
            raise ApiError("conflict", "部门编码已存在", status_code=409)
        for key, value in updates.items():
            setattr(department, key, value)
        self.db.flush()
        self._recompute_paths()
        self.db.commit()
        self.db.refresh(department)
        return department

    def move_department(
        self, department_id: str, parent_id: uuid.UUID | None
    ) -> Department:
        department = self.get_department(department_id)
        if parent_id is not None:
            if parent_id == department.id:
                raise ApiError("invalid_parent", "不能移动到自身", status_code=400)
            parent = self.db.get(Department, parent_id)
            if parent is None:
                raise ApiError("invalid_parent", "上级部门不存在", status_code=400)
            current: Department | None = parent
            while current is not None:
                if current.id == department.id:
                    raise ApiError(
                        "invalid_parent", "不能移动到自己的下级部门", status_code=400
                    )
                current = (
                    self.db.get(Department, current.parent_id)
                    if current.parent_id
                    else None
                )
        department.parent_id = parent_id
        self.db.flush()
        self._recompute_paths()
        self.db.commit()
        self.db.refresh(department)
        return department

    def delete_department(self, department_id: str) -> None:
        department = self.get_department(department_id)
        children = int(
            self.db.scalar(
                select(func.count())
                .select_from(Department)
                .where(Department.parent_id == department.id)
            )
            or 0
        )
        if children:
            raise ApiError("has_children", "存在下级部门，不能删除", status_code=409)
        users = int(
            self.db.scalar(
                select(func.count())
                .select_from(Department.users.property.secondary)
                .where(
                    Department.users.property.secondary.c.department_id
                    == department.id
                )
            )
            or 0
        )
        if users:
            raise ApiError("has_users", "部门下存在用户，不能删除", status_code=409)
        self.db.delete(department)
        self.db.commit()

    def _department_path(
        self, department: Department, parent: Department | None
    ) -> str:
        prefix = parent.path if parent is not None else ""
        return f"{prefix}/{department.code}"

    def _recompute_paths(self) -> None:
        departments = {item.id: item for item in self.list_departments()}
        paths: dict[uuid.UUID, str] = {}

        def path_of(department: Department, seen: set[uuid.UUID]) -> str:
            if department.id in paths:
                return paths[department.id]
            if department.id in seen:
                return f"/{department.code}"
            parent = (
                departments.get(department.parent_id)
                if department.parent_id is not None
                else None
            )
            prefix = (
                path_of(parent, seen | {department.id}) if parent is not None else ""
            )
            paths[department.id] = f"{prefix}/{department.code}"
            return paths[department.id]

        for department in departments.values():
            department.path = path_of(department, set())

    # ---------- function resources ----------

    def list_function_resources(self) -> list[FunctionResource]:
        return list(
            self.db.scalars(
                select(FunctionResource).order_by(
                    FunctionResource.sort_order, FunctionResource.name
                )
            )
        )

    def get_function_resource(self, resource_id: str) -> FunctionResource:
        resource = self.db.get(FunctionResource, _uuid(resource_id, "功能资源"))
        if resource is None:
            raise ApiError("not_found", "功能资源不存在", status_code=404)
        return resource

    def create_function_resource(
        self, payload: FunctionResourceCreate
    ) -> FunctionResource:
        if self.db.scalar(
            select(FunctionResource).where(FunctionResource.code == payload.code)
        ):
            raise ApiError("conflict", "功能资源编码已存在", status_code=409)
        if payload.parent_id is not None and self.db.get(
            FunctionResource, payload.parent_id
        ) is None:
            raise ApiError("invalid_parent", "上级资源不存在", status_code=400)
        resource = FunctionResource(**payload.model_dump())
        self.db.add(resource)
        self.db.commit()
        self.db.refresh(resource)
        return resource

    def update_function_resource(
        self, resource_id: str, payload: FunctionResourceUpdate
    ) -> FunctionResource:
        resource = self.get_function_resource(resource_id)
        updates = payload.model_dump(exclude_unset=True)
        if (
            "code" in updates
            and updates["code"] != resource.code
            and self.db.scalar(
                select(FunctionResource).where(
                    FunctionResource.code == updates["code"]
                )
            )
        ):
            raise ApiError("conflict", "功能资源编码已存在", status_code=409)
        for key, value in updates.items():
            setattr(resource, key, value)
        self.db.commit()
        self.db.refresh(resource)
        return resource

    def delete_function_resource(self, resource_id: str) -> None:
        resource = self.get_function_resource(resource_id)
        children = int(
            self.db.scalar(
                select(func.count())
                .select_from(FunctionResource)
                .where(FunctionResource.parent_id == resource.id)
            )
            or 0
        )
        if children:
            raise ApiError("has_children", "存在下级资源，不能删除", status_code=409)
        if resource.roles:
            raise ApiError("has_roles", "资源已授权给角色，不能删除", status_code=409)
        self.db.delete(resource)
        self.db.commit()

    # ---------- role grants ----------

    def get_role(self, role_id: str) -> Role:
        role = self.db.get(Role, _uuid(role_id, "角色"))
        if role is None:
            raise ApiError("not_found", "角色不存在", status_code=404)
        return role

    def list_role_resources(self, role_id: str) -> list[FunctionResource]:
        role = self.get_role(role_id)
        return sorted(
            role.function_resources,
            key=lambda item: (item.sort_order, item.name),
        )

    def set_role_resources(
        self, role_id: str, resource_ids: list[uuid.UUID]
    ) -> list[FunctionResource]:
        role = self.get_role(role_id)
        resources: list[FunctionResource] = []
        for resource_id in dict.fromkeys(resource_ids):
            resource = self.db.get(FunctionResource, resource_id)
            if resource is None:
                raise ApiError("invalid_resource", "功能资源不存在", status_code=400)
            resources.append(resource)
        role.function_resources = resources
        self.db.commit()
        self.db.refresh(role)
        return self.list_role_resources(role_id)
