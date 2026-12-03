from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.development.schemas import (
    ExploreRead,
    ExploreRequest,
    ExploreResult,
    FileCreate,
    FileRead,
    FolderCreate,
    FolderRead,
    RealtimeDevCreate,
    UdfCreate,
    UdfRead,
)
from app.modules.development.service import DevelopmentService
from app.security.current_user import CurrentUser, DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/development", tags=["development"])

ReadUser = Annotated[User, Depends(require_permission("ops:read"))]
WriteUser = Annotated[User, Depends(require_permission("dev:write"))]


def get_doris_client() -> DorisClient:
    return DorisClient(get_settings())


def get_service(
    db: DbDep, doris: Annotated[DorisClient, Depends(get_doris_client)]
) -> DevelopmentService:
    return DevelopmentService(db, doris)


ServiceDep = Annotated[DevelopmentService, Depends(get_service)]


@router.get("/resource-folders", response_model=list[FolderRead])
def list_folders(_: ReadUser, service: ServiceDep) -> list[FolderRead]:
    return [FolderRead.model_validate(item) for item in service.list_folders()]


@router.post("/resource-folders", response_model=FolderRead, status_code=status.HTTP_201_CREATED)
def create_folder(payload: FolderCreate, _: WriteUser, service: ServiceDep) -> FolderRead:
    return FolderRead.model_validate(service.create_folder(payload))


@router.delete("/resource-folders/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_folder(folder_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_folder(folder_id)


@router.get("/resource-files", response_model=list[FileRead])
def list_files(
    _: ReadUser, service: ServiceDep, folder_id: str | None = Query(default=None)
) -> list[FileRead]:
    return [FileRead.model_validate(item) for item in service.list_files(folder_id)]


@router.post("/resource-files", response_model=FileRead, status_code=status.HTTP_201_CREATED)
def create_file(payload: FileCreate, _: WriteUser, service: ServiceDep) -> FileRead:
    return FileRead.model_validate(service.create_file(payload))


@router.delete("/resource-files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(file_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_file(file_id)


@router.get("/udfs", response_model=list[UdfRead])
def list_udfs(
    _: ReadUser, service: ServiceDep, folder_id: str | None = Query(default=None)
) -> list[UdfRead]:
    return [UdfRead.model_validate(item) for item in service.list_udfs(folder_id)]


@router.post("/udfs", response_model=UdfRead, status_code=status.HTTP_201_CREATED)
def create_udf(payload: UdfCreate, _: WriteUser, service: ServiceDep) -> UdfRead:
    return UdfRead.model_validate(service.create_udf(payload))


@router.delete("/udfs/{udf_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_udf(udf_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_udf(udf_id)


@router.post("/explore", response_model=ExploreResult)
def explore(payload: ExploreRequest, user: CurrentUser, service: ServiceDep) -> ExploreResult:
    return service.explore(user, payload.sql)


@router.get("/explorations", response_model=list[ExploreRead])
def list_explorations(_: ReadUser, service: ServiceDep) -> list[ExploreRead]:
    return [ExploreRead.model_validate(item) for item in service.list_explorations()]


@router.get("/realtime-tasks")
def list_realtime_tasks(_: ReadUser, service: ServiceDep) -> list[dict]:
    return [
        {
            "id": str(item.id),
            "name": item.name,
            "code": item.code,
            "table_name": item.table_name,
            "status": item.status,
        }
        for item in service.list_realtime_views()
    ]


@router.post("/realtime-tasks", status_code=status.HTTP_201_CREATED)
def create_realtime_task(payload: RealtimeDevCreate, _: WriteUser, service: ServiceDep) -> dict:
    model = service.create_realtime_view(payload)
    return {
        "id": str(model.id),
        "name": model.name,
        "code": model.code,
        "table_name": model.table_name,
        "status": model.status,
    }


@router.delete("/realtime-tasks/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_realtime_task(model_id: str, _: WriteUser, service: ServiceDep) -> None:
    service.delete_realtime_view(model_id)
