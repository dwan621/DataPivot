from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.audit.middleware import TraceIdMiddleware
from app.config import get_settings
from app.errors import install_exception_handlers
from app.logging import configure_logging
from app.modules.admin.router import router as admin_router
from app.modules.agent.router import router as agent_router
from app.modules.ai.router import router as ai_router
from app.modules.approval.router import router as approval_router
from app.modules.auth.router import router as auth_router
from app.modules.catalog.router import router as catalog_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.governance.router import router as governance_router
from app.modules.incident.router import router as incident_router
from app.modules.ingestion.router import router as ingestion_router
from app.modules.metrics.router import router as metrics_router
from app.modules.service_gateway.router import router as data_services_router
from app.modules.users.router import roles_router
from app.modules.users.router import router as users_router
from app.modules.warehouse.router import router as warehouse_router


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
    application.include_router(agent_router, prefix="/api/v1")
    application.include_router(ai_router, prefix="/api/v1")
    application.include_router(approval_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(catalog_router, prefix="/api/v1")
    application.include_router(ingestion_router, prefix="/api/v1")
    application.include_router(incident_router, prefix="/api/v1")
    application.include_router(metrics_router, prefix="/api/v1")
    application.include_router(dashboard_router, prefix="/api/v1")
    application.include_router(data_services_router, prefix="/api/v1")
    application.include_router(governance_router, prefix="/api/v1")
    application.include_router(warehouse_router, prefix="/api/v1")
    application.include_router(users_router, prefix="/api/v1")
    application.include_router(roles_router, prefix="/api/v1")
    return application


app = create_app()
