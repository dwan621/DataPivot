from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status

from app.config import get_settings
from app.integrations.doris import DorisClient
from app.integrations.object_store import get_object_store
from app.models import User
from app.modules.ingestion.file_import_service import FileImportTaskService
from app.modules.ingestion.file_service import FileService
from app.modules.ingestion.schemas import (
    BusinessDomainCreate,
    BusinessDomainRead,
    FileAssetRead,
    FileImportRecordList,
    FileImportRecordRead,
    FileImportRequest,
    FileImportResponse,
    FileImportTaskCreate,
    FileImportTaskList,
    FileImportTaskRead,
    FileImportTaskUpdateFile,
    FilePreview,
    IngestionRunList,
    IngestionRunRead,
    IngestionTaskCreate,
    IngestionTaskList,
    IngestionTaskRead,
)
from app.modules.ingestion.service import (
    BusinessDomainService,
    IngestionService,
    build_source,
)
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


def get_file_import_service(db: DbDep, file_service: FileServiceDep) -> FileImportTaskService:
    return FileImportTaskService(db, file_service)


FileImportServiceDep = Annotated[FileImportTaskService, Depends(get_file_import_service)]


def get_domain_service(db: DbDep) -> BusinessDomainService:
    return BusinessDomainService(db)


DomainServiceDep = Annotated[BusinessDomainService, Depends(get_domain_service)]


@router.get("/business-domains", response_model=list[BusinessDomainRead])
def list_business_domains(
    _: ReadUser, service: DomainServiceDep
) -> list[BusinessDomainRead]:
    return [
        BusinessDomainRead.model_validate(item) for item in service.list_domains()
    ]


@router.post(
    "/business-domains",
    response_model=BusinessDomainRead,
    status_code=status.HTTP_201_CREATED,
)
def create_business_domain(
    payload: BusinessDomainCreate, _: DevUser, service: DomainServiceDep
) -> BusinessDomainRead:
    return BusinessDomainRead.model_validate(service.create_domain(payload))


@router.delete(
    "/business-domains/{domain_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_business_domain(
    domain_id: str, _: DevUser, service: DomainServiceDep
) -> None:
    service.delete_domain(domain_id)


@router.post(
    "/tasks",
    response_model=IngestionTaskRead,
    status_code=status.HTTP_201_CREATED,
)
def create_task(payload: IngestionTaskCreate, _: DevUser, service: ServiceDep) -> IngestionTaskRead:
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


@router.get("/file-imports", response_model=FileImportTaskList)
def list_file_import_tasks(
    _: ReadUser,
    service: FileImportServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> FileImportTaskList:
    items, total = service.list_tasks(page_size, (page - 1) * page_size)
    return FileImportTaskList(
        items=[FileImportTaskRead.model_validate(item) for item in items], total=total
    )


@router.post(
    "/file-imports", response_model=FileImportTaskRead, status_code=status.HTTP_201_CREATED
)
def create_file_import_task(
    payload: FileImportTaskCreate, _: DevUser, service: FileImportServiceDep
) -> FileImportTaskRead:
    return FileImportTaskRead.model_validate(service.create_task(payload))


@router.post("/file-imports/{task_id}/update", response_model=FileImportTaskRead)
def update_file_import_task(
    task_id: str,
    payload: FileImportTaskUpdateFile,
    _: DevUser,
    service: FileImportServiceDep,
) -> FileImportTaskRead:
    return FileImportTaskRead.model_validate(service.update_file(task_id, payload.file_id))


@router.post("/file-imports/{task_id}/import", response_model=FileImportRecordRead)
def run_file_import_task(
    task_id: str, _: DevUser, service: FileImportServiceDep
) -> FileImportRecordRead:
    return FileImportRecordRead.model_validate(service.import_task(task_id))


@router.get("/file-imports/{task_id}/records", response_model=FileImportRecordList)
def list_file_import_records(
    task_id: str,
    _: ReadUser,
    service: FileImportServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> FileImportRecordList:
    items, total = service.list_records(task_id, page_size, (page - 1) * page_size)
    return FileImportRecordList(
        items=[FileImportRecordRead.model_validate(item) for item in items], total=total
    )


@router.get("/file-imports/records/{record_id}/download")
def download_file_import_record(
    record_id: str, _: ReadUser, service: FileImportServiceDep
) -> Response:
    file = service.get_record_file(record_id)
    data = get_object_store().get(file.object_key)
    return Response(
        content=data,
        media_type=file.content_type,
        headers={"Content-Disposition": f'attachment; filename="{file.filename}"'},
    )
