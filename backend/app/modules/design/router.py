from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.design.models import ThemeDomain
from app.modules.design.schemas import (
    ExecuteResult,
    InstantiateRequest,
    LayerCreate,
    LayerRead,
    ModelCreate,
    ModelRead,
    ModelUpdate,
    TableLayerCreate,
    TableLayerRead,
    ThemeDomainCreate,
    ThemeDomainRead,
)
from app.modules.design.service import DesignService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["design"])

ReadUser = Annotated[User, Depends(require_permission("catalog:read"))]
WriteUser = Annotated[User, Depends(require_permission("dev:write"))]


def get_doris_client() -> DorisClient:
    return DorisClient(get_settings())


def get_service(
    db: DbDep, doris: Annotated[DorisClient, Depends(get_doris_client)]
) -> DesignService:
    return DesignService(db, doris)


ServiceDep = Annotated[DesignService, Depends(get_service)]


def _domain_tree(items: list[ThemeDomain]) -> list[ThemeDomainRead]:
    nodes = {item.id: ThemeDomainRead.model_validate(item) for item in items}
    roots: list[ThemeDomainRead] = []
    for item in items:
        node = nodes[item.id]
        if item.parent_id is not None and item.parent_id in nodes:
            nodes[item.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots


@router.get("/theme-domain-layers", response_model=list[LayerRead])
def list_layers(_: ReadUser, service: ServiceDep) -> list[LayerRead]:
    return [LayerRead.model_validate(item) for item in service.list_layers()]


@router.post("/theme-domain-layers", response_model=LayerRead, status_code=status.HTTP_201_CREATED)
def create_layer(payload: LayerCreate, _: WriteUser, service: ServiceDep) -> LayerRead:
    return LayerRead.model_validate(service.create_layer(payload))


@router.delete("/theme-domain-layers/{layer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_layer(layer_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_layer(layer_id)


@router.get("/theme-domains", response_model=list[ThemeDomainRead])
def list_domains(_: ReadUser, service: ServiceDep) -> list[ThemeDomainRead]:
    return [ThemeDomainRead.model_validate(item) for item in service.list_domains()]


@router.get("/theme-domains/tree", response_model=list[ThemeDomainRead])
def domain_tree(_: ReadUser, service: ServiceDep) -> list[ThemeDomainRead]:
    return _domain_tree(service.list_domains())


@router.post("/theme-domains", response_model=ThemeDomainRead, status_code=status.HTTP_201_CREATED)
def create_domain(payload: ThemeDomainCreate, _: WriteUser, service: ServiceDep) -> ThemeDomainRead:
    return ThemeDomainRead.model_validate(service.create_domain(payload))


@router.delete("/theme-domains/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_domain(domain_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_domain(domain_id)


@router.get("/table-layers", response_model=list[TableLayerRead])
def list_table_layers(_: ReadUser, service: ServiceDep) -> list[TableLayerRead]:
    return [TableLayerRead.model_validate(item) for item in service.list_table_layers()]


@router.post("/table-layers", response_model=TableLayerRead, status_code=status.HTTP_201_CREATED)
def create_table_layer(
    payload: TableLayerCreate, _: WriteUser, service: ServiceDep
) -> TableLayerRead:
    return TableLayerRead.model_validate(service.create_table_layer(payload))


@router.delete("/table-layers/{layer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_table_layer(layer_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_table_layer(layer_id)


@router.get("/design-models", response_model=list[ModelRead])
def list_models(
    _: ReadUser, service: ServiceDep, model_type: str | None = Query(default=None)
) -> list[ModelRead]:
    return [ModelRead.model_validate(item) for item in service.list_models(model_type)]


@router.post("/design-models", response_model=ModelRead, status_code=status.HTTP_201_CREATED)
def create_model(payload: ModelCreate, _: WriteUser, service: ServiceDep) -> ModelRead:
    return ModelRead.model_validate(service.create_model(payload))


@router.get("/design-models/{model_id}", response_model=ModelRead)
def get_model(model_id: str, _: ReadUser, service: ServiceDep) -> ModelRead:
    return ModelRead.model_validate(service.get_model(model_id))


@router.put("/design-models/{model_id}", response_model=ModelRead)
def update_model(
    model_id: str, payload: ModelUpdate, _: WriteUser, service: ServiceDep
) -> ModelRead:
    return ModelRead.model_validate(service.update_model(model_id, payload))


@router.delete("/design-models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_model(model_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_model(model_id)


@router.post(
    "/design-models/{model_id}/instantiate",
    response_model=ModelRead,
    status_code=status.HTTP_201_CREATED,
)
def instantiate_model(
    model_id: str, payload: InstantiateRequest, _: WriteUser, service: ServiceDep
) -> ModelRead:
    return ModelRead.model_validate(service.instantiate(model_id, payload))


@router.post("/design-models/{model_id}/execute", response_model=ExecuteResult)
def execute_model(model_id: str, _: WriteUser, service: ServiceDep) -> ExecuteResult:
    return ExecuteResult.model_validate(service.execute(model_id))


@router.get("/data-tables")
def list_data_tables(
    _: ReadUser,
    service: ServiceDep,
    keyword: str | None = Query(default=None),
    layer: str | None = Query(default=None),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> dict:
    items, total = service.list_data_tables(keyword, layer, page_size, (page - 1) * page_size)
    return {
        "items": [
            {
                "id": str(item.id),
                "table_name": item.table_name,
                "layer": item.layer,
                "description": item.description,
                "owner": item.owner,
                "tags": item.tags,
                "database_name": item.database_name,
                "row_count": item.row_count,
                "updated_at": item.updated_at,
            }
            for item in items
        ],
        "total": total,
    }
