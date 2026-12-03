from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.errors import ApiError
from app.models import User
from app.modules.catalog.lineage_service import LineageService
from app.modules.catalog.schemas import (
    ColumnRead,
    DataSourceCreate,
    DataSourceRead,
    DataSourceUpdate,
    SyncRequest,
    SyncResult,
    TableDetail,
    TableList,
    TableRead,
    TableUpdate,
)
from app.modules.catalog.service import (
    CatalogService,
    IntrospectorFactory,
    build_introspector,
)
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["catalog"])

ReadUser = Annotated[User, Depends(require_permission("catalog:read"))]
WriteUser = Annotated[User, Depends(require_permission("catalog:write"))]


def get_introspector_factory() -> IntrospectorFactory:
    return build_introspector


def get_catalog_service(
    db: DbDep,
    factory: Annotated[IntrospectorFactory, Depends(get_introspector_factory)],
) -> CatalogService:
    return CatalogService(db, factory)


ServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


def get_lineage_service(db: DbDep) -> LineageService:
    return LineageService(db)


LineageDep = Annotated[LineageService, Depends(get_lineage_service)]


@router.post(
    "/datasources",
    response_model=DataSourceRead,
    status_code=status.HTTP_201_CREATED,
)
def create_datasource(
    payload: DataSourceCreate, _: WriteUser, service: ServiceDep
) -> DataSourceRead:
    return DataSourceRead.model_validate(service.create_datasource(payload))


@router.get("/datasources", response_model=list[DataSourceRead])
def list_datasources(_: ReadUser, service: ServiceDep) -> list[DataSourceRead]:
    return [DataSourceRead.model_validate(item) for item in service.list_datasources()]


@router.get("/datasources/{datasource_id}", response_model=DataSourceRead)
def get_datasource(
    datasource_id: str, _: ReadUser, service: ServiceDep
) -> DataSourceRead:
    return DataSourceRead.model_validate(service.get_datasource(datasource_id))


@router.put("/datasources/{datasource_id}", response_model=DataSourceRead)
def update_datasource(
    datasource_id: str,
    payload: DataSourceUpdate,
    _: WriteUser,
    service: ServiceDep,
) -> DataSourceRead:
    return DataSourceRead.model_validate(
        service.update_datasource(datasource_id, payload)
    )


@router.delete("/datasources/{datasource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_datasource(
    datasource_id: str, _: WriteUser, service: ServiceDep
) -> None:
    service.delete_datasource(datasource_id)


@router.post("/datasources/{datasource_id}/test")
def test_datasource(datasource_id: str, _: WriteUser, service: ServiceDep) -> dict[str, bool]:
    try:
        service.test_connection(datasource_id)
    except Exception as exc:
        raise ApiError("connection_failed", str(exc), status_code=400) from exc
    return {"ok": True}


@router.post("/catalog/sync", response_model=SyncResult)
def sync_catalog(payload: SyncRequest, _: WriteUser, service: ServiceDep) -> SyncResult:
    return service.sync_datasource(payload.datasource_id)


@router.get("/catalog/tables", response_model=TableList)
def list_tables(
    _: ReadUser,
    service: ServiceDep,
    q: str | None = None,
    layer: str | None = None,
    owner: str | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> TableList:
    items, total = service.list_tables(
        q=q,
        limit=page_size,
        offset=(page - 1) * page_size,
        layer=layer,
        owner=owner,
    )
    return TableList(
        items=[TableRead.model_validate(item) for item in items],
        total=total,
    )


@router.get("/catalog/tables/{table_id}", response_model=TableDetail)
def get_table(table_id: str, _: ReadUser, service: ServiceDep) -> TableDetail:
    table, columns = service.get_table(table_id)
    detail = TableDetail.model_validate(table)
    detail.columns = [ColumnRead.model_validate(column) for column in columns]
    return detail


@router.get("/catalog/search", response_model=list[TableRead])
def search_tables(
    _: ReadUser,
    service: ServiceDep,
    q: str = Query(min_length=1),
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[TableRead]:
    return [TableRead.model_validate(item) for item in service.search(q, limit)]


@router.get("/catalog/lineage/{table}")
def get_lineage(
    table: str,
    _: ReadUser,
    service: LineageDep,
    direction: Annotated[str, Query(pattern="^(upstream|downstream)$")] = "downstream",
    depth: Annotated[int, Query(ge=1, le=10)] = 3,
) -> dict:
    graph = (
        service.upstream(table, depth)
        if direction == "upstream"
        else service.downstream(table, depth)
    )
    return {"nodes": graph.nodes, "edges": graph.edges}


@router.get("/catalog/impact/{table}")
def impact_analysis(
    table: str,
    _: ReadUser,
    service: LineageDep,
    depth: Annotated[int, Query(ge=1, le=10)] = 5,
) -> dict:
    return service.impact(table, depth)


@router.put("/catalog/tables/{table_id}", response_model=TableRead)
def update_catalog_table(
    table_id: str, payload: TableUpdate, _: WriteUser, service: ServiceDep
) -> TableRead:
    return TableRead.model_validate(service.update_table_asset(table_id, payload))
