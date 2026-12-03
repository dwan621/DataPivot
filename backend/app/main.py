from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.audit.middleware import TraceIdMiddleware
from app.audit.router import router as audit_router
from app.config import get_settings
from app.errors import install_exception_handlers
from app.logging import configure_logging
from app.modules.admin.router import router as admin_router
from app.modules.approval.router import router as approval_router
from app.modules.asset.permission_router import router as asset_permission_router
from app.modules.asset.router import asset_router
from app.modules.asset.router import router as asset_directory_router
from app.modules.auth.router import router as auth_router
from app.modules.catalog.router import router as catalog_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.design.router import router as design_router
from app.modules.development.router import router as development_router
from app.modules.governance.quality_router import router as quality_router
from app.modules.governance.router import router as governance_router
from app.modules.ingestion.router import router as ingestion_router
from app.modules.management.router import config_router as management_config_router
from app.modules.management.router import router as management_router
from app.modules.metamodel.router import router as metamodel_router
from app.modules.metrics.router import router as metrics_router
from app.modules.org.router import (
    function_router as function_resource_router,
)
from app.modules.org.router import (
    role_resource_router,
)
from app.modules.org.router import (
    router as org_router,
)
from app.modules.policy.router import router as policy_router
from app.modules.service_gateway.catalog_router import router as service_catalog_router
from app.modules.service_gateway.router import router as data_services_router
from app.modules.standards.router import router as standards_router
from app.modules.system.router import router as system_router
from app.modules.users.router import permissions_router, roles_router
from app.modules.users.router import router as users_router
from app.modules.warehouse.router import router as warehouse_router
from app.modules.workbench.router import router as workbench_router
from app.modules.workflow.router import (
    router as workflow_router,
)
from app.modules.workflow.router import (
    run_router as workflow_run_router,
)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()

    application = FastAPI(title="DataPivot API", version=settings.app_version)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(TraceIdMiddleware)
    install_exception_handlers(application)
    application.include_router(admin_router)
    application.include_router(audit_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(org_router, prefix="/api/v1")
    application.include_router(function_resource_router, prefix="/api/v1")
    application.include_router(role_resource_router, prefix="/api/v1")
    application.include_router(approval_router, prefix="/api/v1")
    application.include_router(asset_directory_router, prefix="/api/v1")
    application.include_router(asset_router, prefix="/api/v1")
    application.include_router(asset_permission_router, prefix="/api/v1")
    application.include_router(workbench_router, prefix="/api/v1")
    application.include_router(management_router, prefix="/api/v1")
    application.include_router(management_config_router, prefix="/api/v1")
    application.include_router(metamodel_router, prefix="/api/v1")
    application.include_router(standards_router, prefix="/api/v1")
    application.include_router(design_router, prefix="/api/v1")
    application.include_router(development_router, prefix="/api/v1")
    application.include_router(workflow_router, prefix="/api/v1")
    application.include_router(workflow_run_router, prefix="/api/v1")
    application.include_router(catalog_router, prefix="/api/v1")
    application.include_router(ingestion_router, prefix="/api/v1")
    application.include_router(metrics_router, prefix="/api/v1")
    application.include_router(policy_router, prefix="/api/v1")
    application.include_router(dashboard_router, prefix="/api/v1")
    application.include_router(data_services_router, prefix="/api/v1")
    application.include_router(service_catalog_router, prefix="/api/v1")
    application.include_router(system_router, prefix="/api/v1")
    application.include_router(governance_router, prefix="/api/v1")
    application.include_router(quality_router, prefix="/api/v1")
    application.include_router(warehouse_router, prefix="/api/v1")
    application.include_router(users_router, prefix="/api/v1")
    application.include_router(roles_router, prefix="/api/v1")
    application.include_router(permissions_router, prefix="/api/v1")
    return application


app = create_app()
