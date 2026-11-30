from __future__ import annotations

import hashlib
import secrets
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.modules.service_gateway.models import ApiCallLog, ApiKey, DataApi
from app.modules.service_gateway.schemas import (
    ApiCallLogRead,
    ApiKeyCreated,
    DataApiCreate,
    InvokeResponse,
)

Executor = Callable[[DataApi, dict], tuple[list[str], list[list[Any]]]]


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _default_executor(db: Session) -> Executor:
    def execute(api: DataApi, params: dict) -> tuple[list[str], list[list[Any]]]:
        if api.type != "metric" or not api.metric_code:
            raise ApiError("unsupported_api", "首版仅支持指标模式 API", status_code=400)
        from app.config import get_settings
        from app.integrations.doris import DorisClient
        from app.modules.metrics.schemas import MetricQueryRequest
        from app.modules.metrics.service import MetricService

        request = MetricQueryRequest(
            dimensions=params.get("dimensions", []),
            filters=params.get("filters", {}),
            start=params["start"],
            end=params["end"],
        )
        result = MetricService(db, DorisClient(get_settings())).query(
            api.metric_code, request
        )
        return result.columns, result.rows

    return execute


class ServiceGateway:
    def __init__(self, db: Session, executor: Executor | None = None) -> None:
        self.db = db
        self.executor = executor or _default_executor(db)

    def create_api(self, payload: DataApiCreate) -> DataApi:
        if self.db.scalar(select(DataApi).where(DataApi.code == payload.code)):
            raise ApiError("conflict", "API 编码已存在", status_code=409)
        api = DataApi(
            name=payload.name,
            code=payload.code,
            type=payload.type,
            metric_code=payload.metric_code,
            sql_template=payload.sql_template,
            params_schema={},
            response_schema={},
            status="active",
            version=1,
            cache_ttl=payload.cache_ttl,
            rate_limit_per_min=payload.rate_limit_per_min,
        )
        self.db.add(api)
        self.db.commit()
        self.db.refresh(api)
        return api

    def list_apis(self, limit: int, offset: int) -> tuple[list[DataApi], int]:
        total = int(self.db.scalar(select(func.count()).select_from(DataApi)) or 0)
        items = list(
            self.db.scalars(
                select(DataApi).order_by(DataApi.code).offset(offset).limit(limit)
            )
        )
        return items, total

    def get_api(self, code: str) -> DataApi:
        api = self.db.scalar(select(DataApi).where(DataApi.code == code))
        if api is None:
            raise ApiError("not_found", "数据 API 不存在", status_code=404)
        return api

    def create_key(self, name: str, owner_id: str | None = None) -> ApiKeyCreated:
        raw = "dp_" + secrets.token_urlsafe(24)
        record = ApiKey(
            name=name,
            key_hash=_hash_key(raw),
            key_prefix=raw[:8],
            owner_id=owner_id,
            status="active",
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return ApiKeyCreated(
            id=record.id,
            name=record.name,
            key=raw,
            key_prefix=record.key_prefix,
        )

    def _authenticate(self, raw_key: str | None) -> ApiKey:
        if not raw_key:
            raise ApiError("unauthorized", "缺少 API Key", status_code=401)
        record = self.db.scalar(
            select(ApiKey).where(ApiKey.key_hash == _hash_key(raw_key))
        )
        if record is None or record.status != "active":
            raise ApiError("unauthorized", "API Key 无效", status_code=401)
        if record.expires_at and record.expires_at < datetime.now(UTC):
            raise ApiError("unauthorized", "API Key 已过期", status_code=401)
        return record

    def invoke(
        self, code: str, params: dict, raw_key: str | None
    ) -> InvokeResponse:
        api = self.get_api(code)
        key = self._authenticate(raw_key)
        started = time.perf_counter()
        status = "success"
        error: str | None = None
        columns: list[str] = []
        rows: list[list[Any]] = []
        try:
            columns, rows = self.executor(api, params)
        except Exception as exc:
            status = "failed"
            error = str(exc)
        latency = (time.perf_counter() - started) * 1000
        self.db.add(
            ApiCallLog(
                api_id=api.id,
                api_key_id=key.id,
                status=status,
                latency_ms=latency,
                rows=len(rows),
                cache_hit=False,
                request=params,
                error=error,
            )
        )
        self.db.commit()
        if error:
            raise ApiError("api_error", error, status_code=500)
        return InvokeResponse(columns=columns, rows=rows)

    def list_logs(self, code: str, limit: int, offset: int) -> list[ApiCallLogRead]:
        api = self.get_api(code)
        records = list(
            self.db.scalars(
                select(ApiCallLog)
                .where(ApiCallLog.api_id == api.id)
                .order_by(ApiCallLog.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return [ApiCallLogRead.model_validate(record) for record in records]
