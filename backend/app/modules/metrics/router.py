from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.metrics.schemas import (
    DimensionCreate,
    DimensionRead,
    DimensionUpdate,
    MetricCertificationUpdate,
    MetricCreate,
    MetricList,
    MetricQueryRequest,
    MetricQueryResponse,
    MetricRead,
    MetricUpdate,
    MetricVersionCreate,
    MetricVersionRead,
)
from app.modules.metrics.service import MetricService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["metrics"])

WriteUser = Annotated[User, Depends(require_permission("metric:write"))]
ReadUser = Annotated[User, Depends(require_permission("metric:read"))]


def get_metric_service(db: DbDep) -> MetricService:
    return MetricService(db, DorisClient(get_settings()))


ServiceDep = Annotated[MetricService, Depends(get_metric_service)]


@router.post(
    "/metrics",
    response_model=MetricRead,
    status_code=status.HTTP_201_CREATED,
)
def create_metric(payload: MetricCreate, _: WriteUser, service: ServiceDep) -> MetricRead:
    return MetricRead.model_validate(service.create_metric(payload))


@router.get("/metrics/{code}", response_model=MetricRead)
def get_metric(code: str, _: ReadUser, service: ServiceDep) -> MetricRead:
    return MetricRead.model_validate(service.get_metric(code))


@router.put("/metrics/{code}", response_model=MetricRead)
def update_metric(
    code: str, payload: MetricUpdate, _: WriteUser, service: ServiceDep
) -> MetricRead:
    return MetricRead.model_validate(service.update_metric(code, payload))


@router.delete("/metrics/{code}", status_code=status.HTTP_204_NO_CONTENT)
def delete_metric(code: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_metric(code)


@router.post("/metrics/{code}/certify", response_model=MetricRead)
def certify_metric(
    code: str, payload: MetricCertificationUpdate, _: WriteUser, service: ServiceDep
) -> MetricRead:
    return MetricRead.model_validate(service.certify(code, payload))


@router.get("/metrics/{code}/versions", response_model=list[MetricVersionRead])
def list_versions(code: str, _: ReadUser, service: ServiceDep) -> list[MetricVersionRead]:
    return [MetricVersionRead.model_validate(item) for item in service.list_versions(code)]


@router.get("/metrics/{code}/lineage")
def metric_lineage(code: str, _: ReadUser, service: ServiceDep) -> dict:
    return service.metric_lineage(code)


@router.get("/metrics", response_model=MetricList)
def list_metrics(
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> MetricList:
    items, total = service.list_metrics(limit=page_size, offset=(page - 1) * page_size)
    return MetricList(
        items=[MetricRead.model_validate(item) for item in items],
        total=total,
    )


@router.post("/metrics/{code}/query", response_model=MetricQueryResponse)
def query_metric(
    code: str, payload: MetricQueryRequest, user: ReadUser, service: ServiceDep
) -> MetricQueryResponse:
    return service.query(code, payload, user)


@router.post("/metrics/{code}/versions")
def create_version(
    code: str, payload: MetricVersionCreate, _: WriteUser, service: ServiceDep
) -> dict:
    version = service.create_version(code, payload)
    return {"code": code, "version": version.version}


@router.post(
    "/dimensions",
    response_model=DimensionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_dimension(payload: DimensionCreate, _: WriteUser, service: ServiceDep) -> DimensionRead:
    return DimensionRead.model_validate(service.create_dimension(payload))


@router.get("/dimensions", response_model=list[DimensionRead])
def list_dimensions(_: ReadUser, service: ServiceDep) -> list[DimensionRead]:
    return [DimensionRead.model_validate(item) for item in service.list_dimensions()]


@router.put("/dimensions/{dimension_id}", response_model=DimensionRead)
def update_dimension(
    dimension_id: str, payload: DimensionUpdate, _: WriteUser, service: ServiceDep
) -> DimensionRead:
    return DimensionRead.model_validate(service.update_dimension(dimension_id, payload))


@router.delete("/dimensions/{dimension_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dimension(dimension_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_dimension(dimension_id)
