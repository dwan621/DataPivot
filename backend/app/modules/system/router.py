from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.config import get_settings
from app.models import User
from app.modules.admin.health import get_checks
from app.modules.system.schemas import (
    EnvironmentInfo,
    RuntimeSettings,
    SystemSettingsRead,
)
from app.modules.system.service import SystemSettingService
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(prefix="/system", tags=["system"])
AdminUser = Annotated[User, Depends(require_permission("system:admin"))]
ChecksDep = Annotated[dict[str, Any], Depends(get_checks)]


def get_setting_service(db: DbDep) -> SystemSettingService:
    return SystemSettingService(db, get_settings())


ServiceDep = Annotated[SystemSettingService, Depends(get_setting_service)]


@router.get("/settings", response_model=SystemSettingsRead)
def get_settings_view(_: AdminUser, service: ServiceDep) -> SystemSettingsRead:
    return SystemSettingsRead(
        runtime=service.runtime(), environment=service.environment()
    )


@router.put("/settings", response_model=RuntimeSettings)
def update_settings(
    payload: RuntimeSettings, user: AdminUser, service: ServiceDep
) -> RuntimeSettings:
    return service.update_runtime(payload, user.username)


@router.get("/environment", response_model=EnvironmentInfo)
def get_environment(_: AdminUser, service: ServiceDep) -> EnvironmentInfo:
    return service.environment()


@router.get("/health")
def system_health(_: AdminUser, checks: ChecksDep) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, check in checks.items():
        try:
            check()
            result[name] = "ok"
        except Exception as exc:
            result[name] = f"error: {exc}"
    return result
