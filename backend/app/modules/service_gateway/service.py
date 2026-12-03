from __future__ import annotations

import hashlib
import json
import secrets
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.sql_guard import validate_readonly
from app.modules.service_gateway.models import ApiCallLog, ApiKey, DataApi
from app.modules.service_gateway.schemas import (
    ApiCallLogRead,
    ApiKeyCreated,
    DataApiCreate,
    DataApiUpdate,
    InvokeResponse,
)
from app.redis import get_redis

Executor = Callable[[DataApi, dict], tuple[list[str], list[list[Any]]]]


def _hash_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _default_executor(db: Session) -> Executor:
    def execute(api: DataApi, params: dict) -> tuple[list[str], list[list[Any]]]:
        from app.config import get_settings
        from app.integrations.doris import DorisClient

        if api.type == "metric":
            if not api.metric_code:
                raise ApiError("invalid_api", "指标模式 API 缺少 metric_code", status_code=400)
            from app.modules.metrics.schemas import MetricQueryRequest
            from app.modules.metrics.service import MetricService

            request = MetricQueryRequest(
                dimensions=params.get("dimensions", []),
                filters=params.get("filters", {}),
                start=params["start"],
                end=params["end"],
            )
            result = MetricService(db, DorisClient(get_settings())).query(api.metric_code, request)
            return result.columns, result.rows
        if api.type == "sql":
            if not api.sql_template:
                raise ApiError("invalid_api", "SQL 模式 API 缺少 sql_template", status_code=400)
            from app.modules.catalog.models import TableAsset
            from app.modules.ingestion.models import IngestionTask
            from app.modules.warehouse.models import WarehouseModel

            allowed = {name.lower() for name in db.scalars(select(TableAsset.table_name))} | {
                name.lower() for name in db.scalars(select(WarehouseModel.name))
            }
            allowed |= {name.lower() for name in db.scalars(select(IngestionTask.target_table))}
            sql = validate_readonly(api.sql_template, allowed)
            rows = DorisClient(get_settings()).execute(sql, params)
            columns = list(rows[0].keys()) if rows else []
            return columns, [[row.get(column) for column in columns] for row in rows]
        raise ApiError("unsupported_api", "不支持的数据 API 类型", status_code=400)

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
            params_schema=payload.params_schema,
            response_schema={},
            status="active",
            version=1,
            cache_ttl=payload.cache_ttl,
            rate_limit_per_min=payload.rate_limit_per_min,
            mode=payload.mode,
            directory_id=payload.directory_id,
            asset_id=payload.asset_id,
            request_path=payload.request_path,
            response_mode=payload.response_mode,
            field_format=payload.field_format,
            request_fields=payload.request_fields,
            response_fields=payload.response_fields,
            pagination=payload.pagination,
            variables=payload.variables,
            review_status="draft",
            publish_status="offline",
        )
        self.db.add(api)
        self.db.commit()
        self.db.refresh(api)
        return api

    def list_apis(self, limit: int, offset: int) -> tuple[list[DataApi], int]:
        total = int(self.db.scalar(select(func.count()).select_from(DataApi)) or 0)
        items = list(
            self.db.scalars(select(DataApi).order_by(DataApi.code).offset(offset).limit(limit))
        )
        return items, total

    def get_api(self, code: str) -> DataApi:
        api = self.db.scalar(select(DataApi).where(DataApi.code == code))
        if api is None:
            raise ApiError("not_found", "数据 API 不存在", status_code=404)
        return api

    def update_api(self, code: str, payload: DataApiUpdate) -> DataApi:
        api = self.get_api(code)
        for key, value in payload.model_dump(exclude_unset=True).items():
            setattr(api, key, value)
        api.version += 1
        self.db.commit()
        self.db.refresh(api)
        return api

    def delete_api(self, code: str) -> None:
        api = self.get_api(code)
        self.db.delete(api)
        self.db.commit()

    def list_keys(self) -> list[ApiKey]:
        return list(self.db.scalars(select(ApiKey).order_by(ApiKey.created_at.desc())))

    def revoke_key(self, key_id: str) -> None:
        try:
            key = uuid.UUID(key_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的 API Key ID", status_code=400) from exc
        record = self.db.get(ApiKey, key)
        if record is None:
            raise ApiError("not_found", "API Key 不存在", status_code=404)
        record.status = "revoked"
        self.db.commit()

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
        record = self.db.scalar(select(ApiKey).where(ApiKey.key_hash == _hash_key(raw_key)))
        if record is None or record.status != "active":
            raise ApiError("unauthorized", "API Key 无效", status_code=401)
        if record.expires_at and record.expires_at < datetime.now(UTC):
            raise ApiError("unauthorized", "API Key 已过期", status_code=401)
        return record

    @staticmethod
    def _cache_key(api: DataApi, params: dict) -> str:
        digest = hashlib.sha256(
            json.dumps(params, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        return f"dataapi:cache:{api.code}:{api.version}:{digest}"

    @staticmethod
    def _cache_get(key: str) -> tuple[list[str], list[list[Any]]] | None:
        try:
            raw = get_redis().get(key)
        except Exception:
            return None
        if raw is None:
            return None
        payload = json.loads(raw)
        return payload["columns"], payload["rows"]

    @staticmethod
    def _cache_set(key: str, columns: list[str], rows: list[list[Any]], ttl: int) -> None:
        try:
            get_redis().setex(
                key,
                ttl,
                json.dumps({"columns": columns, "rows": rows}, default=str),
            )
        except Exception:
            return

    @staticmethod
    def _check_rate_limit(api: DataApi, key_id: Any) -> None:
        if api.rate_limit_per_min <= 0:
            return
        try:
            bucket = datetime.now(UTC).strftime("%Y%m%d%H%M")
            redis_key = f"dataapi:rate:{api.code}:{key_id}:{bucket}"
            client = get_redis()
            count = client.incr(redis_key)
            if count == 1:
                client.expire(redis_key, 120)
        except Exception:
            return
        if count > api.rate_limit_per_min:
            raise ApiError("rate_limited", "请求过于频繁，请稍后再试", status_code=429)

    def invoke(self, code: str, params: dict, raw_key: str | None) -> InvokeResponse:
        api = self.get_api(code)
        key = self._authenticate(raw_key)
        self._check_rate_limit(api, key.id)
        started = time.perf_counter()
        status = "success"
        error: str | None = None
        columns: list[str] = []
        rows: list[list[Any]] = []
        cached = False
        cache_key = self._cache_key(api, params) if api.cache_ttl > 0 else None
        if cache_key:
            cached_payload = self._cache_get(cache_key)
            if cached_payload is not None:
                columns, rows = cached_payload
                cached = True
        try:
            if not cached:
                columns, rows = self.executor(api, params)
                if cache_key:
                    self._cache_set(cache_key, columns, rows, api.cache_ttl)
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
                cache_hit=cached,
                request=params,
                error=error,
            )
        )
        self.db.commit()
        if error:
            raise ApiError("api_error", error, status_code=500)
        return InvokeResponse(columns=columns, rows=rows, cached=cached)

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
