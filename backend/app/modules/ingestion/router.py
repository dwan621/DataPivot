from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.ingestion.schemas import (
    IngestionRunList,
    IngestionRunRead,
    IngestionTaskCreate,
    IngestionTaskList,
    IngestionTaskRead,
)
from app.modules.ingestion.service import IngestionService, build_source
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/ingestion", tags=["ingestion"])

DevUser = Annotated[User, Depends(require_permission("dev:write"))]
ReadUser = Annotated[User, Depends(require_permission("ops:read"))]


def get_ingestion_service(db: DbDep) -> IngestionService:
    return IngestionService(db, build_source, DorisClient(get_settings()))


ServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]


@router.post(
    "/tasks",
    response_model=IngestionTaskRead,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    payload: IngestionTaskCreate, _: DevUser, service: ServiceDep
) -> IngestionTaskRead:
    return IngestionTaskRead.model_validate(service.create_task(payload))


@router.get("/tasks", response_model=IngestionTaskList)
def list_tasks(
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> IngestionTaskList:
    items, total = service.list_tasks(limit=page_size, offset=(page - 1) * page_size)
    return IngestionTaskList(
        items=[IngestionTaskRead.model_validate(item) for item in items],
        total=total,
    )


@router.post("/tasks/{task_id}/run", response_model=IngestionRunRead)
def run_task(task_id: str, _: DevUser, service: ServiceDep) -> IngestionRunRead:
    return IngestionRunRead.model_validate(service.run_task(task_id, "api"))


@router.get("/runs", response_model=IngestionRunList)
def list_runs(
    _: ReadUser,
    service: ServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> IngestionRunList:
    items, total = service.list_runs(limit=page_size, offset=(page - 1) * page_size)
    return IngestionRunList(
        items=[IngestionRunRead.model_validate(item) for item in items],
        total=total,
    )
