from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.models import User
from app.modules.incident.fault_injection import FaultInjectionService
from app.modules.incident.schemas import (
    FaultInjectionResult,
    IncidentDetail,
    IncidentEventRead,
    IncidentRead,
)
from app.modules.incident.service import IncidentService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["incidents"])
ReadUser = Annotated[User, Depends(require_permission("ops:read"))]
ApproveUser = Annotated[User, Depends(require_permission("ops:approve"))]
AdminUser = Annotated[User, Depends(require_permission("system:admin"))]


def get_incident_service(db: DbDep) -> IncidentService:
    return IncidentService(db)


def get_fault_service(db: DbDep) -> FaultInjectionService:
    return FaultInjectionService(db)


IncidentDep = Annotated[IncidentService, Depends(get_incident_service)]
FaultDep = Annotated[FaultInjectionService, Depends(get_fault_service)]


@router.get("/incidents", response_model=list[IncidentRead])
def list_incidents(
    _: ReadUser,
    service: IncidentDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> list[IncidentRead]:
    items, _total = service.list_incidents(page_size, (page - 1) * page_size)
    return [IncidentRead.model_validate(item) for item in items]


@router.get("/incidents/{incident_id}", response_model=IncidentDetail)
def get_incident(incident_id: str, _: ReadUser, service: IncidentDep) -> IncidentDetail:
    incident, events = service.get_incident(incident_id)
    detail = IncidentDetail.model_validate(incident)
    detail.events = [IncidentEventRead.model_validate(event) for event in events]
    return detail


@router.post(
    "/admin/fault-injection/{scenario}",
    response_model=IncidentRead,
    status_code=status.HTTP_201_CREATED,
)
def inject_fault(scenario: str, _: ApproveUser, service: FaultDep) -> IncidentRead:
    return IncidentRead.model_validate(service.inject(scenario))


@router.post("/admin/fault-injection/reset", response_model=FaultInjectionResult)
def reset_injection(_: AdminUser, service: FaultDep) -> FaultInjectionResult:
    return FaultInjectionResult(deleted=service.reset())
