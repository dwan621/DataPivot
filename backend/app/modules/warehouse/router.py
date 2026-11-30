from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.integrations.scheduler.local import LocalSchedulerAdapter
from app.models import User
from app.modules.warehouse.schemas import (
    DdlResponse,
    EtlTaskCreate,
    EtlTaskList,
    EtlTaskRead,
    SchedulerRunList,
    SchedulerRunRead,
    SchedulerWorkflowRead,
    WarehouseModelCreate,
    WarehouseModelList,
    WarehouseModelRead,
)
from app.modules.warehouse.service import EtlService, WarehouseService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["warehouse"])

DevUser = Annotated[User, Depends(require_permission("dev:write"))]
ReadUser = Annotated[User, Depends(require_permission("ops:read"))]


def get_warehouse_service(db: DbDep) -> WarehouseService:
    return WarehouseService(db, DorisClient(get_settings()))


def get_etl_service(db: DbDep) -> EtlService:
    doris = DorisClient(get_settings())
    return EtlService(db, doris, LocalSchedulerAdapter(db, doris))


WarehouseDep = Annotated[WarehouseService, Depends(get_warehouse_service)]
EtlDep = Annotated[EtlService, Depends(get_etl_service)]


@router.post(
    "/warehouse/models",
    response_model=WarehouseModelRead,
    status_code=status.HTTP_201_CREATED,
)
def create_model(
    payload: WarehouseModelCreate, _: DevUser, service: WarehouseDep
) -> WarehouseModelRead:
    return WarehouseModelRead.model_validate(service.create_model(payload))


@router.get("/warehouse/models", response_model=WarehouseModelList)
def list_models(
    _: ReadUser,
    service: WarehouseDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> WarehouseModelList:
    items, total = service.list_models(limit=page_size, offset=(page - 1) * page_size)
    return WarehouseModelList(
        items=[WarehouseModelRead.model_validate(item) for item in items],
        total=total,
    )


@router.get("/warehouse/models/{model_id}/ddl", response_model=DdlResponse)
def preview_ddl(model_id: str, _: ReadUser, service: WarehouseDep) -> DdlResponse:
    return DdlResponse(ddl=service.preview_ddl(model_id))


@router.post("/warehouse/models/{model_id}/create-table", response_model=DdlResponse)
def create_table(model_id: str, _: DevUser, service: WarehouseDep) -> DdlResponse:
    return DdlResponse(ddl=service.create_table(model_id))


@router.post(
    "/warehouse/etl-tasks",
    response_model=EtlTaskRead,
    status_code=status.HTTP_201_CREATED,
)
def create_etl_task(payload: EtlTaskCreate, _: DevUser, service: EtlDep) -> EtlTaskRead:
    return EtlTaskRead.model_validate(service.create_task(payload))


@router.get("/warehouse/etl-tasks", response_model=EtlTaskList)
def list_etl_tasks(
    _: ReadUser,
    service: EtlDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> EtlTaskList:
    items, total = service.list_tasks(limit=page_size, offset=(page - 1) * page_size)
    return EtlTaskList(
        items=[EtlTaskRead.model_validate(item) for item in items],
        total=total,
    )


@router.post(
    "/warehouse/etl-tasks/{task_id}/publish",
    response_model=SchedulerWorkflowRead,
)
def publish_etl_task(
    task_id: str, _: DevUser, service: EtlDep
) -> SchedulerWorkflowRead:
    return SchedulerWorkflowRead.model_validate(service.publish(task_id))


@router.post("/warehouse/etl-tasks/{task_id}/run", response_model=SchedulerRunRead)
def run_etl_task(task_id: str, _: DevUser, service: EtlDep) -> SchedulerRunRead:
    return SchedulerRunRead.model_validate(service.run(task_id))


@router.get("/scheduler/runs", response_model=SchedulerRunList)
def list_scheduler_runs(
    _: ReadUser,
    service: EtlDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> SchedulerRunList:
    items, total = service.list_runs(limit=page_size, offset=(page - 1) * page_size)
    return SchedulerRunList(
        items=[SchedulerRunRead.model_validate(item) for item in items],
        total=total,
    )
