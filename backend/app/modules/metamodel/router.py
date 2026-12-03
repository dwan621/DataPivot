from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import User
from app.modules.metamodel.models import MetamodelPackage
from app.modules.metamodel.schemas import (
    MetamodelCreate,
    MetamodelRead,
    MetamodelUpdate,
    PackageCreate,
    PackageRead,
    PackageUpdate,
    RelationCreate,
    RelationRead,
)
from app.modules.metamodel.service import MetamodelService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["metamodel"])

ReadUser = Annotated[User, Depends(require_permission("catalog:read"))]
WriteUser = Annotated[User, Depends(require_permission("governance:write"))]


def get_service(db: DbDep) -> MetamodelService:
    return MetamodelService(db)


ServiceDep = Annotated[MetamodelService, Depends(get_service)]


def _tree(items: list[MetamodelPackage]) -> list[PackageRead]:
    nodes = {item.id: PackageRead.model_validate(item) for item in items}
    roots: list[PackageRead] = []
    for item in items:
        node = nodes[item.id]
        if item.parent_id is not None and item.parent_id in nodes:
            nodes[item.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


@router.get("/metamodel-packages", response_model=list[PackageRead])
def list_packages(_: ReadUser, service: ServiceDep) -> list[PackageRead]:
    return [PackageRead.model_validate(item) for item in service.list_packages()]


@router.get("/metamodel-packages/tree", response_model=list[PackageRead])
def package_tree(_: ReadUser, service: ServiceDep) -> list[PackageRead]:
    return _tree(service.list_packages())


@router.post(
    "/metamodel-packages",
    response_model=PackageRead,
    status_code=status.HTTP_201_CREATED,
)
def create_package(
    payload: PackageCreate, _: WriteUser, service: ServiceDep
) -> PackageRead:
    return PackageRead.model_validate(service.create_package(payload))


@router.put("/metamodel-packages/{package_id}", response_model=PackageRead)
def update_package(
    package_id: str, payload: PackageUpdate, _: WriteUser, service: ServiceDep
) -> PackageRead:
    return PackageRead.model_validate(service.update_package(package_id, payload))


@router.delete(
    "/metamodel-packages/{package_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_package(package_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_package(package_id)


@router.get("/metamodels", response_model=list[MetamodelRead])
def list_metamodels(
    _: ReadUser,
    service: ServiceDep,
    package_id: str | None = Query(default=None),
) -> list[MetamodelRead]:
    return [
        MetamodelRead.model_validate(item)
        for item in service.list_metamodels(package_id)
    ]


@router.post(
    "/metamodels", response_model=MetamodelRead, status_code=status.HTTP_201_CREATED
)
def create_metamodel(
    payload: MetamodelCreate, _: WriteUser, service: ServiceDep
) -> MetamodelRead:
    return MetamodelRead.model_validate(service.create_metamodel(payload))


@router.put("/metamodels/{model_id}", response_model=MetamodelRead)
def update_metamodel(
    model_id: str, payload: MetamodelUpdate, _: WriteUser, service: ServiceDep
) -> MetamodelRead:
    return MetamodelRead.model_validate(service.update_metamodel(model_id, payload))


@router.delete("/metamodels/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_metamodel(model_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_metamodel(model_id)


@router.get("/metamodels/{model_id}/relations", response_model=list[RelationRead])
def list_relations(
    model_id: str, _: ReadUser, service: ServiceDep
) -> list[RelationRead]:
    return [
        RelationRead.model_validate(item) for item in service.list_relations(model_id)
    ]


@router.post(
    "/metamodels/{model_id}/relations",
    response_model=RelationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_relation(
    model_id: str, payload: RelationCreate, _: WriteUser, service: ServiceDep
) -> RelationRead:
    return RelationRead.model_validate(service.create_relation(model_id, payload))


@router.delete(
    "/metamodel-relations/{relation_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_relation(relation_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_relation(relation_id)
