import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    type: Literal["mock", "openai_compatible"] = "openai_compatible"
    base_url: str = ""
    api_key: str | None = None
    enabled: bool = True
    timeout_s: int = Field(default=30, ge=1, le=300)


class ProviderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: str
    base_url: str
    enabled: bool
    timeout_s: int
    created_at: datetime


class ProviderUpdate(BaseModel):
    base_url: str | None = None
    api_key: str | None = None
    enabled: bool | None = None
    timeout_s: int | None = Field(default=None, ge=1, le=300)


class ModelDefCreate(BaseModel):
    provider_id: uuid.UUID
    name: str = Field(min_length=1, max_length=128)
    display_name: str = Field(min_length=1, max_length=128)
    capability: Literal["chat", "embedding"] = "chat"
    context_window: int = 8192
    input_cost_per_1k: float = 0.0
    output_cost_per_1k: float = 0.0
    enabled: bool = True
    is_default: bool = False
    priority: int = 100


class ModelDefRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider_id: uuid.UUID
    name: str
    display_name: str
    capability: str
    context_window: int
    input_cost_per_1k: float
    output_cost_per_1k: float
    enabled: bool
    is_default: bool
    priority: int


class ModelCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_name: str
    capability: str
    status: str
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    error: str | None
    created_at: datetime


class UsageByModel(BaseModel):
    model_name: str
    calls: int
    tokens: int
    cost: float


class UsageSummary(BaseModel):
    calls: int
    failed: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    by_model: list[UsageByModel]


class QuotaUpsert(BaseModel):
    scope: Literal["user", "role", "global"] = "user"
    subject: str = Field(min_length=1, max_length=128)
    daily_call_limit: int = Field(default=1000, ge=0)
    daily_token_limit: int = Field(default=200000, ge=0)
    enabled: bool = True


class QuotaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    scope: str
    subject: str
    daily_call_limit: int
    daily_token_limit: int
    enabled: bool


class GatewayTestRequest(BaseModel):
    message: str = Field(default="ping", min_length=1, max_length=2000)
    model: str | None = None


class GatewayTestResponse(BaseModel):
    content: str
    model: str
    provider: str
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    fallback_used: bool


class KnowledgeDocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=256)
    content: str = Field(min_length=1)
    source_type: Literal["text", "file", "url"] = "text"
    source_uri: str | None = None
    tags: list[str] = Field(default_factory=list)
    visibility: Literal["public", "restricted"] = "public"
    allowed_roles: list[str] = Field(default_factory=list)


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_type: str
    source_uri: str | None
    tags: list[str]
    visibility: str
    allowed_roles: list[str]
    status: str
    chunk_count: int
    created_by: str | None
    created_at: datetime


class KnowledgeChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    chunk_index: int
    content: str
    token_count: int


class KnowledgeDocumentDetail(KnowledgeDocumentRead):
    chunks: list[KnowledgeChunkRead] = Field(default_factory=list)


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


class Citation(BaseModel):
    document_id: uuid.UUID
    chunk_id: uuid.UUID
    title: str
    content: str
    score: float
    source_uri: str | None = None


class KnowledgeSearchResponse(BaseModel):
    query: str
    citations: list[Citation]


class QaSeries(BaseModel):
    name: str
    data: list[float]


class QaChart(BaseModel):
    type: Literal["line", "bar", "table"]
    x: list[str] = Field(default_factory=list)
    series: list[QaSeries] = Field(default_factory=list)


class QaMetricRef(BaseModel):
    code: str
    name: str
    formula: str | None = None
    definition: str | None = None


class QaAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    session_id: uuid.UUID | None = None
    use_llm: bool = False


class QaAnswer(BaseModel):
    session_id: uuid.UUID
    message_id: uuid.UUID
    kind: Literal["metric", "knowledge", "unknown"]
    answer: str
    metric: QaMetricRef | None = None
    sql: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    chart: QaChart | None = None
    citations: list[Citation] = Field(default_factory=list)
    data_source: str | None = None


class QaSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    last_question_at: datetime | None


class QaMessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    payload: dict[str, Any]
    created_at: datetime
