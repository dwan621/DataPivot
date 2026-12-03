from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.audit.service import AuditService
from app.deps import get_client_ip, get_trace_id
from app.models import User
from app.modules.management.schemas import DataLakeCreate, DataLakeRead
from app.modules.management.service import DataLakeService
from app.security.current_user import CurrentUser, DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/data-lakes", tags=["management"])

AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def get_service(db: DbDep) -> DataLakeService:
    return DataLakeService(db)


ServiceDep = Annotated[DataLakeService, Depends(get_service)]


@router.get("", response_model=list[DataLakeRead])
def list_lakes(_: CurrentUser, service: ServiceDep) -> list[DataLakeRead]:
    return [DataLakeRead.model_validate(item) for item in service.list_lakes()]


@router.post("", response_model=DataLakeRead, status_code=status.HTTP_201_CREATED)
def create_lake(
    payload: DataLakeCreate,
    admin: AdminUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> DataLakeRead:
    lake = service.create_lake(payload)
    AuditService(db).record(
        actor_type="user",
        actor_id=str(admin.id),
        action="data_lake.create",
        resource_type="data_lake",
        resource_id=str(lake.id),
        after={"name": lake.name},
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )
    return DataLakeRead.model_validate(lake)


@router.delete("/{lake_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lake(
    lake_id: str,
    admin: AdminUser,
    service: ServiceDep,
    db: DbDep,
    request: Request,
) -> None:
    service.delete_lake(lake_id)
    AuditService(db).record(
        actor_type="user",
        actor_id=str(admin.id),
        action="data_lake.delete",
        resource_type="data_lake",
        resource_id=lake_id,
        ip=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        trace_id=get_trace_id(request),
    )
