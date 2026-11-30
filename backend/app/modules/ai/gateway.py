from __future__ import annotations

import hashlib
import math
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.errors import ApiError
from app.models import User
from app.modules.ai.models import EMBEDDING_DIM, ModelCall, ModelDef, ModelProvider, ModelQuota
from app.modules.ai.schemas import (
    ModelDefCreate,
    ModelDefRead,
    ProviderCreate,
    ProviderUpdate,
    QuotaRead,
    QuotaUpsert,
    UsageByModel,
    UsageSummary,
)
from app.security.secrets import decrypt_secret, encrypt_secret

_MEMORY_COUNTERS: dict[str, int] = {}
_REDIS_RETRY_AFTER = 0.0


@dataclass
class ChatResult:
    content: str
    model: str
    provider: str
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    fallback_used: bool


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _uuid_or_error(value: str, label: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError("invalid_id", f"无效的{label} ID", status_code=400) from exc


class ModelGateway:
    """Model routing, fallback, quota and cost accounting."""

    def __init__(
        self,
        db: Session,
        settings: Settings | None = None,
        redis_client: Any = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self._redis = redis_client
        self._redis_checked = redis_client is not None

    # ------------------------------------------------------------------ quota
    def _redis_or_none(self) -> Any:
        global _REDIS_RETRY_AFTER
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        if time.time() < _REDIS_RETRY_AFTER:
            return None
        try:
            import redis

            self._redis = redis.Redis.from_url(
                self.settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=0.3,
            )
        except Exception:
            self._redis = None
        return self._redis

    def _mark_redis_down(self) -> None:
        global _REDIS_RETRY_AFTER
        _REDIS_RETRY_AFTER = time.time() + 30
        self._redis = None
        self._redis_checked = True

    def _get_counter(self, key: str) -> int:
        client = self._redis_or_none()
        if client is not None:
            try:
                return int(client.get(key) or 0)
            except Exception:
                self._mark_redis_down()
        return _MEMORY_COUNTERS.get(key, 0)

    def _incr_counter(self, key: str, amount: int) -> int:
        client = self._redis_or_none()
        if client is not None:
            try:
                value = int(client.incrby(key, amount))
                if value == amount:
                    client.expire(key, 86400)
                return value
            except Exception:
                self._mark_redis_down()
        value = _MEMORY_COUNTERS.get(key, 0) + amount
        _MEMORY_COUNTERS[key] = value
        return value

    def _quota_limits(self, user: User | None) -> tuple[int, int]:
        quotas = list(self.db.scalars(select(ModelQuota).where(ModelQuota.enabled.is_(True))))
        by_key = {(quota.scope, quota.subject): quota for quota in quotas}
        candidates: list[ModelQuota] = []
        if user is not None:
            for subject in (str(user.id), user.username):
                if ("user", subject) in by_key:
                    candidates.append(by_key[("user", subject)])
            for role in user.roles:
                if ("role", role.code) in by_key:
                    candidates.append(by_key[("role", role.code)])
        if ("global", "*") in by_key:
            candidates.append(by_key[("global", "*")])
        if candidates:
            return candidates[0].daily_call_limit, candidates[0].daily_token_limit
        return self.settings.model_daily_call_limit, self.settings.model_daily_token_limit

    def _quota_keys(self, user: User | None) -> tuple[str, str]:
        day = date.today().isoformat()
        subject = str(user.id) if user is not None else "anonymous"
        return (
            f"ai:quota:{day}:{subject}:calls",
            f"ai:quota:{day}:{subject}:tokens",
        )

    def _enforce_quota(self, user: User | None) -> None:
        call_limit, _token_limit = self._quota_limits(user)
        call_key, _ = self._quota_keys(user)
        if call_limit >= 0 and self._get_counter(call_key) >= call_limit:
            raise ApiError(
                "quota_exceeded",
                f"今日模型调用次数已达上限（{call_limit}）",
                status_code=429,
            )
        self._incr_counter(call_key, 1)

    def _add_tokens(self, user: User | None, tokens: int) -> None:
        _call_limit, token_limit = self._quota_limits(user)
        _call_key, token_key = self._quota_keys(user)
        used = self._incr_counter(token_key, tokens)
        if token_limit >= 0 and used > token_limit:
            raise ApiError(
                "quota_exceeded",
                f"今日模型 token 用量已达上限（{token_limit}）",
                status_code=429,
            )

    # -------------------------------------------------------------- routing
    def _candidates(
        self, capability: str, model: str | None
    ) -> list[tuple[ModelDef, ModelProvider]]:
        stmt = (
            select(ModelDef, ModelProvider)
            .join(ModelProvider, ModelDef.provider_id == ModelProvider.id)
            .where(
                ModelDef.capability == capability,
                ModelDef.enabled.is_(True),
                ModelProvider.enabled.is_(True),
            )
        )
        if model:
            stmt = stmt.where(ModelDef.name == model)
        stmt = stmt.order_by(
            ModelDef.is_default.desc(),
            ModelDef.priority.asc(),
            ModelDef.created_at.asc(),
        )
        return [(model_def, provider) for model_def, provider in self.db.execute(stmt).all()]

    def _api_key(self, provider: ModelProvider) -> str | None:
        if not provider.api_key_enc:
            return None
        try:
            return decrypt_secret(provider.api_key_enc)
        except Exception as exc:
            raise RuntimeError("提供商密钥解密失败") from exc

    def _openai_chat(
        self,
        provider: ModelProvider,
        model_def: ModelDef,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
    ) -> dict[str, Any]:
        base = provider.base_url.rstrip("/")
        if not base:
            raise RuntimeError("提供商 base_url 为空")
        headers = {"Content-Type": "application/json"}
        key = self._api_key(provider)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        response = httpx.post(
            f"{base}/chat/completions",
            headers=headers,
            json={
                "model": model_def.name,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=provider.timeout_s,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
        payload: dict[str, Any] = response.json()
        if not payload.get("choices"):
            raise RuntimeError("模型响应缺少 choices")
        return payload

    @staticmethod
    def _mock_chat(messages: list[dict[str, str]]) -> str:
        last = next(
            (
                message["content"]
                for message in reversed(messages)
                if message.get("role") == "user"
            ),
            "",
        )
        return f"（Mock 模型）已处理请求：{last[:120]}"

    @staticmethod
    def _mock_vector(text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        normalized = text.strip() or "empty"
        grams = [
            normalized[index : index + 2]
            for index in range(max(1, len(normalized) - 1))
        ]
        for gram in grams:
            digest = hashlib.sha256(gram.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIM
            vector[index] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _record_call(
        self,
        *,
        provider: ModelProvider,
        model_name: str,
        capability: str,
        status: str,
        latency_ms: int,
        prompt_tokens: int,
        completion_tokens: int,
        cost: float,
        user: User | None,
        trace_id: str | None,
        error: str | None = None,
    ) -> None:
        self.db.add(
            ModelCall(
                provider_id=provider.id,
                model_name=model_name,
                capability=capability,
                status=status,
                latency_ms=latency_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                cost=cost,
                error=error[:1000] if error else None,
                user_id=user.id if user is not None else None,
                trace_id=trace_id,
            )
        )
        self.db.commit()

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        user: User | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 800,
        trace_id: str | None = None,
    ) -> ChatResult:
        self._enforce_quota(user)
        prompt_text = "\n".join(message.get("content", "") for message in messages)
        prompt_estimate = estimate_tokens(prompt_text)
        candidates = self._candidates("chat", model)
        if not candidates:
            raise ApiError("model_unavailable", "未配置可用的对话模型", status_code=503)
        errors: list[str] = []
        fallback_used = False
        for model_def, provider in candidates:
            started = time.perf_counter()
            try:
                if provider.type == "mock":
                    content = self._mock_chat(messages)
                    prompt_tokens = prompt_estimate
                    completion_tokens = estimate_tokens(content)
                else:
                    payload = self._openai_chat(
                        provider, model_def, messages, temperature, max_tokens
                    )
                    content = str(payload["choices"][0]["message"]["content"])
                    usage = payload.get("usage") or {}
                    prompt_tokens = int(usage.get("prompt_tokens") or prompt_estimate)
                    completion_tokens = int(
                        usage.get("completion_tokens") or estimate_tokens(content)
                    )
                latency_ms = int((time.perf_counter() - started) * 1000)
                cost = (
                    prompt_tokens / 1000 * model_def.input_cost_per_1k
                    + completion_tokens / 1000 * model_def.output_cost_per_1k
                )
                self._record_call(
                    provider=provider,
                    model_name=model_def.name,
                    capability="chat",
                    status="succeeded",
                    latency_ms=latency_ms,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost=cost,
                    user=user,
                    trace_id=trace_id,
                )
                self._add_tokens(user, prompt_tokens + completion_tokens)
                return ChatResult(
                    content=content,
                    model=model_def.name,
                    provider=provider.name,
                    latency_ms=latency_ms,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    cost=cost,
                    fallback_used=fallback_used,
                )
            except Exception as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                errors.append(f"{model_def.name}: {type(exc).__name__}: {exc}")
                fallback_used = True
                self._record_call(
                    provider=provider,
                    model_name=model_def.name,
                    capability="chat",
                    status="failed",
                    latency_ms=latency_ms,
                    prompt_tokens=0,
                    completion_tokens=0,
                    cost=0.0,
                    user=user,
                    trace_id=trace_id,
                    error=f"{type(exc).__name__}: {exc}",
                )
        raise ApiError(
            "model_unavailable",
            "所有对话模型调用失败",
            status_code=503,
            details={"errors": errors[:5]},
        )

    def _openai_embedding(
        self, provider: ModelProvider, model_def: ModelDef, texts: list[str]
    ) -> list[list[float]]:
        base = provider.base_url.rstrip("/")
        if not base:
            raise RuntimeError("提供商 base_url 为空")
        headers = {"Content-Type": "application/json"}
        key = self._api_key(provider)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        response = httpx.post(
            f"{base}/embeddings",
            headers=headers,
            json={"model": model_def.name, "input": texts},
            timeout=provider.timeout_s,
        )
        if response.status_code >= 400:
            raise RuntimeError(f"HTTP {response.status_code}: {response.text[:300]}")
        payload: dict[str, Any] = response.json()
        data = sorted(payload.get("data", []), key=lambda item: item.get("index", 0))
        vectors: list[list[float]] = [list(item["embedding"]) for item in data]
        if len(vectors) != len(texts):
            raise RuntimeError("embedding 响应数量不匹配")
        for vector in vectors:
            if len(vector) != EMBEDDING_DIM:
                raise RuntimeError(
                    f"embedding 维度为 {len(vector)}，平台要求 {EMBEDDING_DIM}"
                )
        return vectors

    def embed(
        self,
        texts: list[str],
        *,
        user: User | None = None,
        model: str | None = None,
        trace_id: str | None = None,
    ) -> list[list[float]]:
        if not texts:
            return []
        self._enforce_quota(user)
        prompt_tokens = sum(estimate_tokens(text) for text in texts)
        candidates = self._candidates("embedding", model)
        if not candidates:
            raise ApiError("model_unavailable", "未配置可用的向量模型", status_code=503)
        errors: list[str] = []
        for model_def, provider in candidates:
            started = time.perf_counter()
            try:
                if provider.type == "mock":
                    vectors = [self._mock_vector(text) for text in texts]
                else:
                    vectors = self._openai_embedding(provider, model_def, texts)
                latency_ms = int((time.perf_counter() - started) * 1000)
                cost = prompt_tokens / 1000 * model_def.input_cost_per_1k
                self._record_call(
                    provider=provider,
                    model_name=model_def.name,
                    capability="embedding",
                    status="succeeded",
                    latency_ms=latency_ms,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=0,
                    cost=cost,
                    user=user,
                    trace_id=trace_id,
                )
                self._add_tokens(user, prompt_tokens)
                return vectors
            except Exception as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                errors.append(f"{model_def.name}: {type(exc).__name__}: {exc}")
                self._record_call(
                    provider=provider,
                    model_name=model_def.name,
                    capability="embedding",
                    status="failed",
                    latency_ms=latency_ms,
                    prompt_tokens=0,
                    completion_tokens=0,
                    cost=0.0,
                    user=user,
                    trace_id=trace_id,
                    error=f"{type(exc).__name__}: {exc}",
                )
        raise ApiError(
            "model_unavailable",
            "所有向量模型调用失败",
            status_code=503,
            details={"errors": errors[:5]},
        )

    # --------------------------------------------------------------- catalog
    def create_provider(self, payload: ProviderCreate) -> ModelProvider:
        if self.db.scalar(select(ModelProvider).where(ModelProvider.name == payload.name)):
            raise ApiError("conflict", "提供商名称已存在", status_code=409)
        provider = ModelProvider(
            name=payload.name,
            type=payload.type,
            base_url=payload.base_url,
            api_key_enc=encrypt_secret(payload.api_key) if payload.api_key else None,
            enabled=payload.enabled,
            timeout_s=payload.timeout_s,
        )
        self.db.add(provider)
        self.db.commit()
        self.db.refresh(provider)
        return provider

    def update_provider(self, provider_id: str, payload: ProviderUpdate) -> ModelProvider:
        provider = self.db.get(ModelProvider, _uuid_or_error(provider_id, "提供商"))
        if provider is None:
            raise ApiError("not_found", "提供商不存在", status_code=404)
        if payload.base_url is not None:
            provider.base_url = payload.base_url
        if payload.api_key is not None:
            provider.api_key_enc = encrypt_secret(payload.api_key) if payload.api_key else None
        if payload.enabled is not None:
            provider.enabled = payload.enabled
        if payload.timeout_s is not None:
            provider.timeout_s = payload.timeout_s
        self.db.commit()
        self.db.refresh(provider)
        return provider

    def list_providers(self) -> list[ModelProvider]:
        return list(self.db.scalars(select(ModelProvider).order_by(ModelProvider.name)))

    def create_model(self, payload: ModelDefCreate) -> ModelDef:
        provider = self.db.get(ModelProvider, payload.provider_id)
        if provider is None:
            raise ApiError("not_found", "提供商不存在", status_code=404)
        if payload.is_default:
            for existing in self.db.scalars(
                select(ModelDef).where(
                    ModelDef.capability == payload.capability,
                    ModelDef.is_default.is_(True),
                )
            ):
                existing.is_default = False
        model_def = ModelDef(
            provider_id=payload.provider_id,
            name=payload.name,
            display_name=payload.display_name,
            capability=payload.capability,
            context_window=payload.context_window,
            input_cost_per_1k=payload.input_cost_per_1k,
            output_cost_per_1k=payload.output_cost_per_1k,
            enabled=payload.enabled,
            is_default=payload.is_default,
            priority=payload.priority,
        )
        self.db.add(model_def)
        self.db.commit()
        self.db.refresh(model_def)
        return model_def

    def list_models(self) -> list[ModelDef]:
        return list(
            self.db.scalars(select(ModelDef).order_by(ModelDef.capability, ModelDef.priority))
        )

    def list_calls(self, limit: int, offset: int) -> tuple[list[ModelCall], int]:
        total = int(self.db.scalar(select(func.count()).select_from(ModelCall)) or 0)
        items = list(
            self.db.scalars(
                select(ModelCall)
                .order_by(ModelCall.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return items, total

    def usage_summary(self, days: int = 7) -> UsageSummary:
        since = datetime.now(UTC) - timedelta(days=days)
        rows: list[Any] = list(
            self.db.execute(
                select(
                    ModelCall.model_name,
                    func.count(ModelCall.id),
                    func.coalesce(
                        func.sum(ModelCall.prompt_tokens + ModelCall.completion_tokens), 0
                    ),
                    func.coalesce(func.sum(ModelCall.cost), 0.0),
                )
                .where(ModelCall.created_at >= since)
                .group_by(ModelCall.model_name)
                .order_by(func.count(ModelCall.id).desc())
            ).all()
        )
        failed = int(
            self.db.scalar(
                select(func.count())
                .select_from(ModelCall)
                .where(ModelCall.created_at >= since, ModelCall.status == "failed")
            )
            or 0
        )
        prompt_tokens = int(
            self.db.scalar(
                select(func.coalesce(func.sum(ModelCall.prompt_tokens), 0)).where(
                    ModelCall.created_at >= since
                )
            )
            or 0
        )
        completion_tokens = int(
            self.db.scalar(
                select(func.coalesce(func.sum(ModelCall.completion_tokens), 0)).where(
                    ModelCall.created_at >= since
                )
            )
            or 0
        )
        cost = float(
            self.db.scalar(
                select(func.coalesce(func.sum(ModelCall.cost), 0.0)).where(
                    ModelCall.created_at >= since
                )
            )
            or 0.0
        )
        return UsageSummary(
            calls=sum(int(row[1]) for row in rows),
            failed=failed,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost=cost,
            by_model=[
                UsageByModel(
                    model_name=str(row[0]),
                    calls=int(row[1]),
                    tokens=int(row[2]),
                    cost=float(row[3]),
                )
                for row in rows
            ],
        )

    def set_quota(self, payload: QuotaUpsert) -> ModelQuota:
        quota = self.db.scalar(
            select(ModelQuota).where(
                ModelQuota.scope == payload.scope,
                ModelQuota.subject == payload.subject,
            )
        )
        if quota is None:
            quota = ModelQuota(scope=payload.scope, subject=payload.subject)
            self.db.add(quota)
        quota.daily_call_limit = payload.daily_call_limit
        quota.daily_token_limit = payload.daily_token_limit
        quota.enabled = payload.enabled
        self.db.commit()
        self.db.refresh(quota)
        return quota

    def list_quotas(self) -> list[ModelQuota]:
        return list(
            self.db.scalars(select(ModelQuota).order_by(ModelQuota.scope, ModelQuota.subject))
        )


def model_to_read(model_def: ModelDef) -> ModelDefRead:
    return ModelDefRead.model_validate(model_def)


def quota_to_read(quota: ModelQuota) -> QuotaRead:
    return QuotaRead.model_validate(quota)
