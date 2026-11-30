from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.integrations.object_store import get_object_store
from app.models import User
from app.modules.ingestion.file_service import FileService
from app.modules.ingestion.schemas import (
    FileAssetRead,
    FileImportRequest,
    FileImportResponse,
    FilePreview,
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


def get_file_service(db: DbDep) -> FileService:
    return FileService(db, get_object_store(), DorisClient(get_settings()))


FileServiceDep = Annotated[FileService, Depends(get_file_service)]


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



@router.post(
    "/files",
    response_model=FileAssetRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    service: FileServiceDep,
    user: DevUser,
    file: Annotated[UploadFile, File()],
) -> FileAssetRead:
    data = await file.read()
    asset = service.upload(
        filename=file.filename or "upload.csv",
        data=data,
        content_type=file.content_type or "application/octet-stream",
        uploaded_by=user.username,
    )
    return FileAssetRead(
        id=asset.id,
        filename=asset.filename,
        content_type=asset.content_type,
        size_bytes=asset.size_bytes,
        encoding=asset.encoding,
        schema_info=asset.schema,
        status=asset.status,
        uploaded_by=asset.uploaded_by,
    )


@router.get("/files/{file_id}/preview", response_model=FilePreview)
def preview_file(
    file_id: str,
    _: ReadUser,
    service: FileServiceDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> FilePreview:
    return FilePreview(items=service.preview(file_id, limit))


@router.post("/files/{file_id}/import", response_model=FileImportResponse)
def import_file(
    file_id: str,
    payload: FileImportRequest,
    _: DevUser,
    service: FileServiceDep,
) -> FileImportResponse:
    result = service.import_to_ods(file_id, payload.mapping, payload.target_table)
    return FileImportResponse(
        rows_written=result.rows_written,
        target_table=result.target_table,
    )
