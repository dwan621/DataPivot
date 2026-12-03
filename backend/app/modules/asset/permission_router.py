from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import User
from app.modules.asset.permissions import AssetPermissionService
from app.modules.asset.schemas import (
    GrantRead,
    PermissionRequestCreate,
    PermissionRequestRead,
)
from app.security.current_user import CurrentUser, DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["asset"])

AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def get_service(db: DbDep) -> AssetPermissionService:
    return AssetPermissionService(db)


ServiceDep = Annotated[AssetPermissionService, Depends(get_service)]


@router.post(
    "/assets/{asset_id}/permission-requests",
    response_model=PermissionRequestRead,
    status_code=status.HTTP_201_CREATED,
)
def create_permission_request(
    asset_id: str,
    payload: PermissionRequestCreate,
    user: CurrentUser,
    service: ServiceDep,
) -> PermissionRequestRead:
    return PermissionRequestRead.model_validate(service.create_request(user, asset_id, payload))


@router.get("/asset-permission-requests", response_model=list[PermissionRequestRead])
def list_permission_requests(
    user: CurrentUser,
    service: ServiceDep,
    status_filter: str | None = Query(default=None, alias="status"),
    mine: bool = Query(default=False),
) -> list[PermissionRequestRead]:
    return [
        PermissionRequestRead.model_validate(item)
        for item in service.list_requests(user, status_filter, mine)
    ]


@router.post(
    "/asset-permission-requests/{request_id}/approve",
    response_model=PermissionRequestRead,
)
def approve_permission_request(
    request_id: str, admin: AdminUser, service: ServiceDep
) -> PermissionRequestRead:
    return PermissionRequestRead.model_validate(service.act(request_id, True, admin))


@router.post(
    "/asset-permission-requests/{request_id}/reject",
    response_model=PermissionRequestRead,
)
def reject_permission_request(
    request_id: str, admin: AdminUser, service: ServiceDep
) -> PermissionRequestRead:
    return PermissionRequestRead.model_validate(service.act(request_id, False, admin))


@router.post(
    "/asset-permission-requests/{request_id}/cancel",
    response_model=PermissionRequestRead,
)
def cancel_permission_request(
    request_id: str, user: CurrentUser, service: ServiceDep
) -> PermissionRequestRead:
    return PermissionRequestRead.model_validate(service.cancel(request_id, user))


@router.get("/asset-grants", response_model=list[GrantRead])
def list_grants(
    user: CurrentUser,
    service: ServiceDep,
    asset_id: str | None = Query(default=None),
) -> list[GrantRead]:
    return [GrantRead.model_validate(item) for item in service.list_grants(user, asset_id)]


@router.post("/asset-grants/{grant_id}/revoke", response_model=GrantRead)
def revoke_grant(grant_id: str, _: AdminUser, service: ServiceDep) -> GrantRead:
    return GrantRead.model_validate(service.revoke(grant_id))


@router.get("/asset-grants/check/{asset_id}")
def check_grant(asset_id: str, user: CurrentUser, service: ServiceDep) -> dict:
    return service.check(user, asset_id)
