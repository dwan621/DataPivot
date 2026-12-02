from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.models import User
from app.modules.dashboard.schemas import DashboardResponse
from app.modules.dashboard.service import DashboardService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["dashboard"])
ReadUser = Annotated[User, Depends(require_permission("dashboard:read"))]


def get_dashboard_service(db: DbDep) -> DashboardService:
    return DashboardService(db)


@router.get("/dashboards/project-ops", response_model=DashboardResponse)
def project_ops_dashboard(
    user: ReadUser,
    service: Annotated[DashboardService, Depends(get_dashboard_service)],
    start: date | None = None,
    end: date | None = None,
) -> DashboardResponse:
    return service.project_ops(user=user, start=start, end=end)
