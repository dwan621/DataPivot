from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import StreamingResponse

from app.config import get_settings
from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.models import User
from app.modules.ai.gateway import ModelGateway
from app.modules.ai.knowledge import KnowledgeService
from app.modules.ai.qa import QaService
from app.modules.ai.schemas import (
    GatewayTestRequest,
    GatewayTestResponse,
    KnowledgeDocumentCreate,
    KnowledgeDocumentDetail,
    KnowledgeDocumentRead,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ModelCallRead,
    ModelDefCreate,
    ModelDefRead,
    ProviderCreate,
    ProviderRead,
    ProviderUpdate,
    QaAnswer,
    QaAskRequest,
    QaMessageRead,
    QaSessionRead,
    QuotaRead,
    QuotaUpsert,
    UsageSummary,
)
from app.security.current_user import DbDep
from app.security.rbac import require_permission

router = APIRouter(tags=["ai"])

AiRead = Annotated[User, Depends(require_permission("ai:read"))]
AiWrite = Annotated[User, Depends(require_permission("ai:write"))]
KnowledgeRead = Annotated[User, Depends(require_permission("knowledge:read"))]
KnowledgeWrite = Annotated[User, Depends(require_permission("knowledge:write"))]
QaUser = Annotated[User, Depends(require_permission("qa:ask"))]


def get_gateway(db: DbDep) -> ModelGateway:
    return ModelGateway(db)


GatewayDep = Annotated[ModelGateway, Depends(get_gateway)]


def get_knowledge(db: DbDep, gateway: GatewayDep) -> KnowledgeService:
    return KnowledgeService(db, gateway)


KnowledgeDep = Annotated[KnowledgeService, Depends(get_knowledge)]


def get_qa(db: DbDep, gateway: GatewayDep, knowledge: KnowledgeDep) -> QaService:
    return QaService(db, gateway, knowledge, DorisClient(get_settings()))


QaDep = Annotated[QaService, Depends(get_qa)]


# ------------------------------------------------------------------ gateway
@router.post(
    "/ai/providers",
    response_model=ProviderRead,
    status_code=status.HTTP_201_CREATED,
)
def create_provider(
    payload: ProviderCreate, _: AiWrite, service: GatewayDep
) -> ProviderRead:
    return ProviderRead.model_validate(service.create_provider(payload))


@router.get("/ai/providers", response_model=list[ProviderRead])
def list_providers(_: AiRead, service: GatewayDep) -> list[ProviderRead]:
    return [ProviderRead.model_validate(item) for item in service.list_providers()]


@router.put("/ai/providers/{provider_id}", response_model=ProviderRead)
def update_provider(
    provider_id: str, payload: ProviderUpdate, _: AiWrite, service: GatewayDep
) -> ProviderRead:
    return ProviderRead.model_validate(service.update_provider(provider_id, payload))


@router.post(
    "/ai/models",
    response_model=ModelDefRead,
    status_code=status.HTTP_201_CREATED,
)
def create_model(
    payload: ModelDefCreate, _: AiWrite, service: GatewayDep
) -> ModelDefRead:
    return ModelDefRead.model_validate(service.create_model(payload))


@router.get("/ai/models", response_model=list[ModelDefRead])
def list_models(_: AiRead, service: GatewayDep) -> list[ModelDefRead]:
    return [ModelDefRead.model_validate(item) for item in service.list_models()]


@router.get("/ai/calls")
def list_calls(
    _: AiRead,
    service: GatewayDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> dict[str, Any]:
    items, total = service.list_calls(page_size, (page - 1) * page_size)
    return {
        "items": [ModelCallRead.model_validate(item) for item in items],
        "total": total,
    }


@router.get("/ai/usage", response_model=UsageSummary)
def usage_summary(
    _: AiRead,
    service: GatewayDep,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
) -> UsageSummary:
    return service.usage_summary(days)


@router.get("/ai/quotas", response_model=list[QuotaRead])
def list_quotas(_: AiRead, service: GatewayDep) -> list[QuotaRead]:
    return [QuotaRead.model_validate(item) for item in service.list_quotas()]


@router.put("/ai/quotas", response_model=QuotaRead)
def set_quota(payload: QuotaUpsert, _: AiWrite, service: GatewayDep) -> QuotaRead:
    return QuotaRead.model_validate(service.set_quota(payload))


@router.post("/ai/gateway/test", response_model=GatewayTestResponse)
def gateway_test(
    payload: GatewayTestRequest, user: AiWrite, service: GatewayDep
) -> GatewayTestResponse:
    result = service.chat(
        [{"role": "user", "content": payload.message}],
        user=user,
        model=payload.model,
        max_tokens=200,
    )
    return GatewayTestResponse(
        content=result.content,
        model=result.model,
        provider=result.provider,
        latency_ms=result.latency_ms,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        cost=result.cost,
        fallback_used=result.fallback_used,
    )


# ---------------------------------------------------------------- knowledge
@router.post(
    "/ai/knowledge/documents",
    response_model=KnowledgeDocumentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_document(
    payload: KnowledgeDocumentCreate,
    user: KnowledgeWrite,
    service: KnowledgeDep,
) -> KnowledgeDocumentRead:
    return KnowledgeDocumentRead.model_validate(service.create_document(payload, user))


@router.post(
    "/ai/knowledge/documents/upload",
    response_model=KnowledgeDocumentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    user: KnowledgeWrite,
    service: KnowledgeDep,
    file: Annotated[UploadFile, File()],
    title: Annotated[str | None, Form()] = None,
) -> KnowledgeDocumentRead:
    raw = await file.read()
    if len(raw) > 1_000_000:
        raise ApiError("file_too_large", "文件不能超过 1MB", status_code=413)
    content = raw.decode("utf-8", errors="replace")
    payload = KnowledgeDocumentCreate(
        title=title or file.filename or "未命名文档",
        content=content,
        source_type="file",
        source_uri=file.filename,
    )
    return KnowledgeDocumentRead.model_validate(service.create_document(payload, user))


@router.get("/ai/knowledge/documents")
def list_documents(
    user: KnowledgeRead,
    service: KnowledgeDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> dict[str, Any]:
    items, total = service.list_documents(page_size, (page - 1) * page_size, user)
    return {
        "items": [KnowledgeDocumentRead.model_validate(item) for item in items],
        "total": total,
    }


@router.get(
    "/ai/knowledge/documents/{document_id}",
    response_model=KnowledgeDocumentDetail,
)
def get_document(
    document_id: str, user: KnowledgeRead, service: KnowledgeDep
) -> KnowledgeDocumentDetail:
    return service.get_document(document_id, user)


@router.delete(
    "/ai/knowledge/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_document(
    document_id: str, _: KnowledgeWrite, service: KnowledgeDep
) -> None:
    service.delete_document(document_id)


@router.post("/ai/knowledge/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    payload: KnowledgeSearchRequest, user: KnowledgeRead, service: KnowledgeDep
) -> KnowledgeSearchResponse:
    return KnowledgeSearchResponse(
        query=payload.query,
        citations=service.search(payload.query, user, payload.top_k),
    )


# ----------------------------------------------------------------------- qa
@router.post("/qa/ask", response_model=QaAnswer)
def ask(payload: QaAskRequest, user: QaUser, service: QaDep) -> QaAnswer:
    return service.ask(payload, user)


@router.post("/qa/ask/stream")
def ask_stream(payload: QaAskRequest, user: QaUser, service: QaDep) -> StreamingResponse:
    return StreamingResponse(
        service.ask_stream(payload, user), media_type="text/event-stream"
    )


@router.get("/qa/sessions", response_model=list[QaSessionRead])
def list_sessions(
    user: QaUser,
    service: QaDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[QaSessionRead]:
    items = service.list_sessions(user, page_size, (page - 1) * page_size)
    return [QaSessionRead.model_validate(item) for item in items]


@router.get("/qa/sessions/{session_id}/messages", response_model=list[QaMessageRead])
def list_session_messages(
    session_id: str, user: QaUser, service: QaDep
) -> list[QaMessageRead]:
    return service.messages_to_read(service.get_session_messages(session_id, user))
