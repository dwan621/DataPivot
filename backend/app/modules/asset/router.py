from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.models import User
from app.modules.asset.models import AssetDirectory
from app.modules.asset.schemas import (
    AssetCreate,
    AssetList,
    AssetRead,
    AssetUpdate,
    DirectoryCreate,
    DirectoryRead,
    DirectoryUpdate,
)
from app.modules.asset.service import AssetService, _uuid
from app.security.current_user import CurrentUser, DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/asset-directories", tags=["asset"])
asset_router = APIRouter(prefix="/assets", tags=["asset"])

AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def get_service(db: DbDep) -> AssetService:
    return AssetService(db)


ServiceDep = Annotated[AssetService, Depends(get_service)]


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


def _directory_tree(items: list[AssetDirectory]) -> list[DirectoryRead]:
    nodes = {item.id: DirectoryRead.model_validate(item) for item in items}
    roots: list[DirectoryRead] = []
    for item in items:
        node = nodes[item.id]
        if item.parent_id is not None and item.parent_id in nodes:
            nodes[item.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


@router.get("", response_model=list[DirectoryRead])
def list_directories(_: CurrentUser, service: ServiceDep) -> list[DirectoryRead]:
    return [DirectoryRead.model_validate(item) for item in service.list_directories()]


@router.get("/tree", response_model=list[DirectoryRead])
def directory_tree(_: CurrentUser, service: ServiceDep) -> list[DirectoryRead]:
    return _directory_tree(service.list_directories())


@router.post("", response_model=DirectoryRead, status_code=status.HTTP_201_CREATED)
def create_directory(
    payload: DirectoryCreate,
    user: AdminUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> DirectoryRead:
    directory = service.create_directory(payload)
    _audit(
        db,
        user,
        request,
        "asset_directory.create",
        "asset_directory",
        str(directory.id),
        {"name": directory.name, "code": directory.code},
    )
    return DirectoryRead.model_validate(directory)


@router.put("/{directory_id}", response_model=DirectoryRead)
def update_directory(
    directory_id: str,
    payload: DirectoryUpdate,
    user: AdminUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> DirectoryRead:
    directory = service.update_directory(directory_id, payload)
    _audit(
        db,
        user,
        request,
        "asset_directory.update",
        "asset_directory",
        str(directory.id),
    )
    return DirectoryRead.model_validate(directory)


@router.delete("/{directory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_directory(
    directory_id: str,
    user: AdminUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> None:
    service.delete_directory(directory_id)
    _audit(
        db, user, request, "asset_directory.delete", "asset_directory", directory_id
    )


@asset_router.get("", response_model=AssetList)
def list_assets(
    _: CurrentUser,
    service: ServiceDep,
    directory_id: str | None = Query(default=None),
    asset_type: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> AssetList:
    directory_uuid = _uuid(directory_id, "资产目录") if directory_id else None
    items, total = service.list_assets(
        directory_uuid, asset_type, keyword, page_size, (page - 1) * page_size
    )
    return AssetList(items=[AssetRead.model_validate(item) for item in items], total=total)


@asset_router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetCreate,
    user: CurrentUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> AssetRead:
    asset = service.create_asset(payload)
    _audit(
        db,
        user,
        request,
        "asset.publish",
        "data_asset",
        str(asset.id),
        {"name": asset.name, "asset_type": asset.asset_type},
    )
    return AssetRead.model_validate(asset)


@asset_router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: str, _: CurrentUser, service: ServiceDep) -> AssetRead:
    return AssetRead.model_validate(service.get_asset(asset_id))


@asset_router.put("/{asset_id}", response_model=AssetRead)
def update_asset(
    asset_id: str,
    payload: AssetUpdate,
    user: CurrentUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> AssetRead:
    asset = service.update_asset(asset_id, payload)
    _audit(db, user, request, "asset.update", "data_asset", asset_id)
    return AssetRead.model_validate(asset)


@asset_router.post("/{asset_id}/offline", response_model=AssetRead)
def offline_asset(
    asset_id: str,
    user: CurrentUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> AssetRead:
    asset = service.offline_asset(asset_id)
    _audit(db, user, request, "asset.offline", "data_asset", asset_id)
    return AssetRead.model_validate(asset)


@asset_router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(
    asset_id: str,
    user: CurrentUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> None:
    service.delete_asset(asset_id)
    _audit(db, user, request, "asset.delete", "data_asset", asset_id)
