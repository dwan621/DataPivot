from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import install_exception_handlers
from app.logging import configure_logging
from app.modules.admin.router import router as admin_router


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
    install_exception_handlers(application)
    application.include_router(admin_router)
    return application


app = create_app()
