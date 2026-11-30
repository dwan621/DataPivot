from fastapi import APIRouter

from app.modules.admin.health import router as health_router

router = APIRouter()
router.include_router(health_router)
