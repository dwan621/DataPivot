from collections.abc import Callable
from typing import Annotated

import pymysql
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from minio import Minio
from sqlalchemy import text

from app.config import Settings, get_settings
from app.db import get_engine
from app.redis import get_redis

router = APIRouter(tags=["admin"])

CheckFn = Callable[[], None]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _database_check() -> None:
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def _redis_check() -> None:
    get_redis().ping()


def _doris_check(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    connection = pymysql.connect(
        host=settings.doris_host,
        port=settings.doris_port,
        user=settings.doris_user,
        password=settings.doris_password,
        database=settings.doris_database,
        connect_timeout=2,
        read_timeout=2,
        write_timeout=2,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    finally:
        connection.close()


def _minio_check(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    if not settings.minio_enabled:
        raise RuntimeError("MinIO is disabled (MINIO_IMAGE_BLOCKED)")
    client = Minio(
        settings.minio_endpoint,
        access_key=settings.minio_access_key,
        secret_key=settings.minio_secret_key,
        secure=False,
    )
    if not client.bucket_exists(settings.minio_bucket):
        raise RuntimeError(f"MinIO bucket {settings.minio_bucket!r} does not exist")


def _scheduler_check() -> None:
    # Local scheduler is always available; DS readiness is added in M4.
    return None


def get_checks() -> dict[str, CheckFn]:
    return {
        "database": _database_check,
        "redis": _redis_check,
        "doris": _doris_check,
        "minio": _minio_check,
        "scheduler": _scheduler_check,
    }


@router.get("/healthz")
def healthz(settings: SettingsDep) -> dict[str, str]:
    return {
        "status": "ok",
        "service": "datapivot-api",
        "version": settings.app_version,
    }


@router.get("/readyz")
def readyz(checks: Annotated[dict[str, CheckFn], Depends(get_checks)]) -> JSONResponse:
    results: dict[str, str] = {}
    for name, check in checks.items():
        try:
            check()
            results[name] = "ok"
        except Exception as exc:  # noqa: BLE001 - readiness reports every failure
            results[name] = f"error: {type(exc).__name__}: {exc}"
    status = "ok" if all(value == "ok" for value in results.values()) else "degraded"
    return JSONResponse(
        status_code=200 if status == "ok" else 503,
        content={"status": status, "checks": results},
    )
