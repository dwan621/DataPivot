from __future__ import annotations

import re
import uuid
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import User
from app.modules.ai.gateway import ModelGateway, estimate_tokens
from app.modules.ai.models import KbChunk, KbDocument
from app.modules.ai.schemas import (
    Citation,
    KnowledgeChunkRead,
    KnowledgeDocumentCreate,
    KnowledgeDocumentDetail,
)

CHUNK_SIZE = 500
CHUNK_OVERLAP = 80
RRF_K = 60


def chunk_text(content: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = content.strip()
    if not text:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _query_terms(query: str) -> list[str]:
    parts = [
        part
        for part in re.split(r"[\s,，。？?！!、;；:：\"'“”‘’()（）\[\]【】]+", query)
        if part.strip()
    ]
    terms: list[str] = []
    for part in parts:
        if len(part) <= 4:
            terms.append(part)
        else:
            terms.extend(part[index : index + 3] for index in range(len(part) - 2))
    seen: set[str] = set()
    result: list[str] = []
    for term in terms:
        if term not in seen:
            seen.add(term)
            result.append(term)
    return result[:10]


class KnowledgeService:
    def __init__(self, db: Session, gateway: ModelGateway | None = None) -> None:
        self.db = db
        self.gateway = gateway or ModelGateway(db)

    def create_document(
        self, payload: KnowledgeDocumentCreate, user: User | None
    ) -> KbDocument:
        document = KbDocument(
            title=payload.title,
            source_type=payload.source_type,
            source_uri=payload.source_uri,
            content=payload.content,
            tags=payload.tags,
            visibility=payload.visibility,
            allowed_roles=payload.allowed_roles,
            status="indexing",
            created_by=user.username if user is not None else "system",
        )
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)

        chunks = chunk_text(payload.content)
        vectors: list[list[float] | None]
        try:
            vectors = list(self.gateway.embed(chunks, user=user))
            status = "ready"
        except Exception:
            vectors = [None for _ in chunks]
            status = "keyword_only"

        for index, chunk in enumerate(chunks):
            vector = vectors[index] if index < len(vectors) else None
            self.db.add(
                KbChunk(
                    document_id=document.id,
                    chunk_index=index,
                    content=chunk,
                    token_count=estimate_tokens(chunk),
                    embedding=vector,
                    metadata_json={"source_type": payload.source_type},
                )
            )
        document.chunk_count = len(chunks)
        document.status = status
        self.db.commit()
        self.db.refresh(document)
        return document

    def list_documents(
        self, limit: int, offset: int, user: User
    ) -> tuple[list[KbDocument], int]:
        role_codes = {role.code for role in user.roles}
        documents = [
            document
            for document in self.db.scalars(
                select(KbDocument).order_by(KbDocument.created_at.desc())
            )
            if self._allowed(document, role_codes)
        ]
        return documents[offset : offset + limit], len(documents)

    def _get_document(self, document_id: str) -> KbDocument:
        try:
            key = uuid.UUID(document_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的文档 ID", status_code=400) from exc
        document = self.db.get(KbDocument, key)
        if document is None:
            raise ApiError("not_found", "知识库文档不存在", status_code=404)
        return document

    def get_document(
        self, document_id: str, user: User
    ) -> KnowledgeDocumentDetail:
        document = self._get_document(document_id)
        role_codes = {role.code for role in user.roles}
        if not self._allowed(document, role_codes):
            raise ApiError("forbidden", "无权访问该文档", status_code=403)
        chunks = list(
            self.db.scalars(
                select(KbChunk)
                .where(KbChunk.document_id == document.id)
                .order_by(KbChunk.chunk_index)
            )
        )
        detail = KnowledgeDocumentDetail.model_validate(document)
        detail.chunks = [KnowledgeChunkRead.model_validate(chunk) for chunk in chunks]
        return detail

    def delete_document(self, document_id: str) -> None:
        document = self._get_document(document_id)
        self.db.delete(document)
        self.db.commit()

    @staticmethod
    def _allowed(document: KbDocument, role_codes: set[str]) -> bool:
        if document.visibility == "public" or "admin" in role_codes:
            return True
        return bool(set(document.allowed_roles) & role_codes)

    def search(self, query: str, user: User, top_k: int = 5) -> list[Citation]:
        role_codes = {role.code for role in user.roles}
        documents = {
            document.id: document for document in self.db.scalars(select(KbDocument))
        }
        allowed_docs = {
            document_id
            for document_id, document in documents.items()
            if self._allowed(document, role_codes)
        }
        if not allowed_docs:
            return []

        scores: dict[uuid.UUID, float] = {}
        chunks: dict[uuid.UUID, KbChunk] = {}

        try:
            query_vector = self.gateway.embed([query], user=user)[0]
            distance = KbChunk.embedding.cosine_distance(query_vector)
            vector_rows: list[Any] = list(
                self.db.execute(
                    select(KbChunk, distance.label("distance"))
                    .where(
                        KbChunk.embedding.isnot(None),
                        KbChunk.document_id.in_(allowed_docs),
                    )
                    .order_by(distance)
                    .limit(40)
                ).all()
            )
            for rank, (chunk, _distance) in enumerate(vector_rows, start=1):
                scores[chunk.id] = scores.get(chunk.id, 0.0) + 1 / (RRF_K + rank)
                chunks[chunk.id] = chunk
        except Exception:
            pass

        terms = _query_terms(query)
        conditions = []
        if query.strip():
            conditions.append(KbChunk.content.ilike(f"%{query.strip()[:100]}%"))
        conditions.extend(KbChunk.content.ilike(f"%{term}%") for term in terms)
        if conditions:
            keyword_rows = list(
                self.db.scalars(
                    select(KbChunk)
                    .where(
                        KbChunk.document_id.in_(allowed_docs),
                        or_(*conditions),
                    )
                    .order_by(KbChunk.document_id, KbChunk.chunk_index)
                    .limit(40)
                )
            )
            for rank, chunk in enumerate(keyword_rows, start=1):
                scores[chunk.id] = scores.get(chunk.id, 0.0) + 1 / (RRF_K + rank)
                chunks[chunk.id] = chunk

        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:top_k]
        citations: list[Citation] = []
        for chunk_id, score in ordered:
            chunk = chunks[chunk_id]
            document = documents[chunk.document_id]
            citations.append(
                Citation(
                    document_id=document.id,
                    chunk_id=chunk.id,
                    title=document.title,
                    content=chunk.content,
                    score=round(score, 6),
                    source_uri=document.source_uri,
                )
            )
        return citations
