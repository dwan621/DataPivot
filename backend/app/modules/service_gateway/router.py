from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, status

from app.models import User
from app.modules.service_gateway.schemas import (
    ApiCallLogRead,
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyRead,
    DataApiCreate,
    DataApiRead,
    DataApiUpdate,
    InvokeRequest,
    InvokeResponse,
)
from app.modules.service_gateway.service import ServiceGateway
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["data-services"])
WriteUser = Annotated[User, Depends(require_permission("service:write"))]
ReadUser = Annotated[User, Depends(require_permission("ops:read"))]


def get_gateway(db: DbDep) -> ServiceGateway:
    return ServiceGateway(db)


GatewayDep = Annotated[ServiceGateway, Depends(get_gateway)]


@router.post(
    "/data-apis",
    response_model=DataApiRead,
    status_code=status.HTTP_201_CREATED,
)
def create_api(payload: DataApiCreate, _: WriteUser, service: GatewayDep) -> DataApiRead:
    return DataApiRead.model_validate(service.create_api(payload))


@router.get("/data-apis", response_model=list[DataApiRead])
def list_apis(
    _: ReadUser,
    service: GatewayDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[DataApiRead]:
    items, _total = service.list_apis(limit=page_size, offset=(page - 1) * page_size)
    return [DataApiRead.model_validate(item) for item in items]


@router.put("/data-apis/{code}", response_model=DataApiRead)
def update_api(code: str, payload: DataApiUpdate, _: WriteUser, service: GatewayDep) -> DataApiRead:
    return DataApiRead.model_validate(service.update_api(code, payload))


@router.delete("/data-apis/{code}", status_code=status.HTTP_204_NO_CONTENT)
def delete_api(code: str, _: WriteUser, service: GatewayDep) -> None:
    service.delete_api(code)


@router.get("/data-apis/keys", response_model=list[ApiKeyRead])
def list_keys(_: ReadUser, service: GatewayDep) -> list[ApiKeyRead]:
    return [ApiKeyRead.model_validate(item) for item in service.list_keys()]


@router.delete("/data-apis/keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(key_id: str, _: WriteUser, service: GatewayDep) -> None:
    service.revoke_key(key_id)


@router.post("/data-apis/keys", response_model=ApiKeyCreated, status_code=201)
def create_key(payload: ApiKeyCreate, user: WriteUser, service: GatewayDep) -> ApiKeyCreated:
    return service.create_key(payload.name, user.username)


@router.post("/data-apis/{code}/invoke", response_model=InvokeResponse)
def invoke_api(
    code: str,
    payload: InvokeRequest,
    service: GatewayDep,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> InvokeResponse:
    return service.invoke(code, payload.params, x_api_key)


@router.get("/data-apis/{code}/logs", response_model=list[ApiCallLogRead])
def list_logs(
    code: str,
    _: ReadUser,
    service: GatewayDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[ApiCallLogRead]:
    return service.list_logs(code, page_size, (page - 1) * page_size)
