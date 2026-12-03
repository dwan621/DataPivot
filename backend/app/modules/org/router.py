from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.models import User
from app.modules.org.models import Department, FunctionResource
from app.modules.org.schemas import (
    DepartmentCreate,
    DepartmentMove,
    DepartmentRead,
    DepartmentUpdate,
    FunctionResourceCreate,
    FunctionResourceRead,
    FunctionResourceUpdate,
    RoleFunctionGrant,
)
from app.modules.org.service import OrgService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/departments", tags=["org"])
function_router = APIRouter(prefix="/function-resources", tags=["org"])
role_resource_router = APIRouter(
    prefix="/roles/{role_id}/function-resources", tags=["org"]
)

AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def get_service(db: DbDep) -> OrgService:
    return OrgService(db)


ServiceDep = Annotated[OrgService, Depends(get_service)]


def _audit(
    db: DbDep,
    actor: User,
    request: Request,
    action: str,
    resource_type: str,
    resource_id: str,
    after: dict | None = None,
) -> None:
    AuditService(db).record(
        actor_type="user",
        actor_id=str(actor.id),
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        after=after,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )


def _department_tree(items: list[Department]) -> list[DepartmentRead]:
    nodes = {item.id: DepartmentRead.model_validate(item) for item in items}
    roots: list[DepartmentRead] = []
    for item in items:
        node = nodes[item.id]
        if item.parent_id is not None and item.parent_id in nodes:
            nodes[item.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


def _resource_tree(items: list[FunctionResource]) -> list[FunctionResourceRead]:
    nodes = {item.id: FunctionResourceRead.model_validate(item) for item in items}
    roots: list[FunctionResourceRead] = []
    for item in items:
        node = nodes[item.id]
        if item.parent_id is not None and item.parent_id in nodes:
            nodes[item.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


@router.get("", response_model=list[DepartmentRead])
def list_departments(_: AdminUser, service: ServiceDep) -> list[DepartmentRead]:
    return [
        DepartmentRead.model_validate(item) for item in service.list_departments()
    ]


@router.get("/tree", response_model=list[DepartmentRead])
def department_tree(_: AdminUser, service: ServiceDep) -> list[DepartmentRead]:
    return _department_tree(service.list_departments())


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> DepartmentRead:
    department = service.create_department(payload)
    _audit(
        db,
        admin,
        request,
        "department.create",
        "department",
        str(department.id),
        {"name": department.name, "code": department.code},
    )
    return DepartmentRead.model_validate(department)


@router.put("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: str,
    payload: DepartmentUpdate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> DepartmentRead:
    department = service.update_department(department_id, payload)
    _audit(
        db,
        admin,
        request,
        "department.update",
        "department",
        str(department.id),
        {"name": department.name, "code": department.code},
    )
    return DepartmentRead.model_validate(department)


@router.post("/{department_id}/move", response_model=DepartmentRead)
def move_department(
    department_id: str,
    payload: DepartmentMove,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> DepartmentRead:
    department = service.move_department(department_id, payload.parent_id)
    _audit(
        db,
        admin,
        request,
        "department.move",
        "department",
        str(department.id),
        {"parent_id": str(department.parent_id) if department.parent_id else None},
    )
    return DepartmentRead.model_validate(department)


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: str,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> None:
    service.delete_department(department_id)
    _audit(db, admin, request, "department.delete", "department", department_id)


@function_router.get("", response_model=list[FunctionResourceRead])
def list_function_resources(
    _: AdminUser, service: ServiceDep
) -> list[FunctionResourceRead]:
    return [
        FunctionResourceRead.model_validate(item)
        for item in service.list_function_resources()
    ]


@function_router.get("/tree", response_model=list[FunctionResourceRead])
def function_resource_tree(
    _: AdminUser, service: ServiceDep
) -> list[FunctionResourceRead]:
    return _resource_tree(service.list_function_resources())


@function_router.post(
    "", response_model=FunctionResourceRead, status_code=status.HTTP_201_CREATED
)
def create_function_resource(
    payload: FunctionResourceCreate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> FunctionResourceRead:
    resource = service.create_function_resource(payload)
    _audit(
        db,
        admin,
        request,
        "function_resource.create",
        "function_resource",
        str(resource.id),
        {"code": resource.code, "name": resource.name},
    )
    return FunctionResourceRead.model_validate(resource)


@function_router.put("/{resource_id}", response_model=FunctionResourceRead)
def update_function_resource(
    resource_id: str,
    payload: FunctionResourceUpdate,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> FunctionResourceRead:
    resource = service.update_function_resource(resource_id, payload)
    _audit(
        db,
        admin,
        request,
        "function_resource.update",
        "function_resource",
        str(resource.id),
        {"code": resource.code, "name": resource.name},
    )
    return FunctionResourceRead.model_validate(resource)


@function_router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_function_resource(
    resource_id: str,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> None:
    service.delete_function_resource(resource_id)
    _audit(
        db,
        admin,
        request,
        "function_resource.delete",
        "function_resource",
        resource_id,
    )


@role_resource_router.get("", response_model=list[FunctionResourceRead])
def list_role_function_resources(
    role_id: str, _: AdminUser, service: ServiceDep
) -> list[FunctionResourceRead]:
    return [
        FunctionResourceRead.model_validate(item)
        for item in service.list_role_resources(role_id)
    ]


@role_resource_router.put("", response_model=list[FunctionResourceRead])
def set_role_function_resources(
    role_id: str,
    payload: RoleFunctionGrant,
    db: DbDep,
    admin: AdminUser,
    request: Request,
    service: ServiceDep,
) -> list[FunctionResourceRead]:
    resources = service.set_role_resources(role_id, payload.resource_ids)
    _audit(
        db,
        admin,
        request,
        "role.function_resources",
        "role",
        role_id,
        {"resource_ids": [str(item.id) for item in resources]},
    )
    return [FunctionResourceRead.model_validate(item) for item in resources]
