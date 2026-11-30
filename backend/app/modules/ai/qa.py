from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.sql_guard import validate_readonly
from app.models import User
from app.modules.ai.gateway import ModelGateway
from app.modules.ai.knowledge import KnowledgeService
from app.modules.ai.models import QaMessage, QaSession
from app.modules.ai.schemas import (
    Citation,
    QaAnswer,
    QaAskRequest,
    QaChart,
    QaMessageRead,
    QaMetricRef,
    QaSeries,
)
from app.modules.metrics.models import Metric
from app.modules.metrics.query import MetricQueryError, build_metric_sql


def _shift_month(day: date, months: int) -> date:
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, 1)


def _resolve_range(question: str, today: date | None = None) -> tuple[date, date]:
    current = today or date.today()
    month_start = date(current.year, current.month, 1)
    if "上月" in question:
        return _shift_month(month_start, -1), month_start - timedelta(days=1)
    if "本月" in question:
        return month_start, current
    if "今年" in question:
        return date(current.year, 1, 1), current
    return _shift_month(month_start, -5), current


def _demo_rows(metric: Metric, start: date, end: date) -> list[dict[str, Any]]:
    months: list[str] = []
    cursor = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    while cursor <= last:
        months.append(cursor.strftime("%Y-%m"))
        cursor = _shift_month(cursor, 1)
    digest = hashlib.sha256(metric.code.encode("utf-8")).digest()
    base = 60 + digest[0] % 25
    rows: list[dict[str, Any]] = []
    for index, month in enumerate(months):
        value = round(base + (digest[(index + 1) % len(digest)] % 11) - 5 + index * 0.6, 2)
        value = (
            max(0.0, min(value, 100.0))
            if "率" in metric.name
            else max(0.0, value)
        )
        rows.append({"stat_month": month, metric.code: value})
    return rows


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if hasattr(value, "__float__"):
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    return None


def _build_chart(columns: list[str], rows: list[list[Any]]) -> QaChart:
    if not columns or not rows:
        return QaChart(type="table")
    numeric_indexes = [
        index
        for index in range(1, len(columns))
        if all(_as_float(row[index]) is not None for row in rows)
    ]
    if not numeric_indexes:
        return QaChart(type="table")
    first = columns[0].lower()
    if len(columns) >= 3:
        x_values: list[str] = []
        groups: dict[str, dict[str, float]] = {}
        for row in rows:
            x_value = str(row[0])
            if x_value not in x_values:
                x_values.append(x_value)
            group = str(row[1])
            value = _as_float(row[numeric_indexes[0]]) or 0.0
            groups.setdefault(group, {})[x_value] = value
        return QaChart(
            type="bar",
            x=x_values,
            series=[
                QaSeries(name=name, data=[values.get(x, 0.0) for x in x_values])
                for name, values in groups.items()
            ],
        )
    if any(token in first for token in ("month", "date", "dt", "stat_")):
        return QaChart(
            type="line",
            x=[str(row[0]) for row in rows],
            series=[
                QaSeries(
                    name=columns[index],
                    data=[float(_as_float(row[index]) or 0.0) for row in rows],
                )
                for index in numeric_indexes
            ],
        )
    return QaChart(type="table")


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class QaService:
    def __init__(
        self,
        db: Session,
        gateway: ModelGateway | None = None,
        knowledge: KnowledgeService | None = None,
        doris: DorisClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.gateway = gateway or ModelGateway(db)
        self.knowledge = knowledge or KnowledgeService(db, self.gateway)
        self.doris = doris
        self.settings = settings or get_settings()

    # ------------------------------------------------------------- sessions
    def list_sessions(self, user: User, limit: int, offset: int) -> list[QaSession]:
        return list(
            self.db.scalars(
                select(QaSession)
                .where(QaSession.user_id == user.id)
                .order_by(
                    QaSession.last_question_at.desc().nullslast(),
                    QaSession.created_at.desc(),
                )
                .offset(offset)
                .limit(limit)
            )
        )

    def get_session_messages(self, session_id: str, user: User) -> list[QaMessage]:
        try:
            key = uuid.UUID(session_id)
        except ValueError as exc:
            raise ApiError("invalid_id", "无效的会话 ID", status_code=400) from exc
        session = self.db.get(QaSession, key)
        if session is None or session.user_id != user.id:
            raise ApiError("not_found", "会话不存在", status_code=404)
        return list(
            self.db.scalars(
                select(QaMessage)
                .where(QaMessage.session_id == session.id)
                .order_by(QaMessage.created_at, QaMessage.id)
            )
        )

    def _get_or_create_session(
        self, session_id: uuid.UUID | None, question: str, user: User
    ) -> QaSession:
        if session_id is not None:
            session = self.db.get(QaSession, session_id)
            if session is None or session.user_id != user.id:
                raise ApiError("not_found", "会话不存在", status_code=404)
            return session
        session = QaSession(
            user_id=user.id,
            title=question[:60],
            last_question_at=datetime.now(UTC),
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session

    # -------------------------------------------------------------- routing
    @staticmethod
    def _resolve_metric(db: Session, question: str) -> Metric | None:
        metrics = list(db.scalars(select(Metric).where(Metric.status == "active")))
        lowered = question.lower()
        best: Metric | None = None
        best_score = 0
        for metric in metrics:
            score = 0
            if metric.code and metric.code.lower() in lowered:
                score += 100
            if metric.name and metric.name in question:
                score += 60 + len(metric.name)
            if score > best_score:
                best = metric
                best_score = score
        return best if best_score >= 60 else None

    def _safe_citations(self, question: str, user: User, top_k: int = 3) -> list[Citation]:
        try:
            return self.knowledge.search(question, user, top_k)
        except Exception:
            return []

    def _metric_answer(
        self,
        metric: Metric,
        question: str,
        user: User,
        citations: list[Citation],
        dimensions: list[str],
    ) -> dict[str, Any]:
        start, end = _resolve_range(question)
        source_tables = set(metric.source_tables)
        if not source_tables:
            raise ApiError("metric_invalid", "指标未配置来源表", status_code=400)
        try:
            sql, params = build_metric_sql(metric, dimensions, {}, start, end)
            guarded = validate_readonly(sql, source_tables)
        except (MetricQueryError, ValueError) as exc:
            raise ApiError("metric_invalid", str(exc), status_code=400) from exc

        rows: list[dict[str, Any]]
        data_source = "doris"
        try:
            if self.doris is None:
                raise RuntimeError("Doris 客户端未配置")
            rows = self.doris.execute(guarded, params)
        except Exception as exc:
            if not self.settings.qa_demo_fallback:
                raise ApiError(
                    "doris_unavailable",
                    f"Doris 查询失败: {exc}",
                    status_code=503,
                ) from exc
            dimensions = []
            sql, params = build_metric_sql(metric, [], {}, start, end)
            guarded = validate_readonly(sql, source_tables)
            rows = _demo_rows(metric, start, end)
            data_source = "demo"

        columns = list(rows[0].keys()) if rows else []
        matrix = [[row.get(column) for column in columns] for row in rows]
        chart = _build_chart(columns, matrix)

        values: list[float] = []
        if rows and len(columns) >= 2:
            values = [
                numeric
                for row in rows
                if (numeric := _as_float(row.get(columns[-1]))) is not None
            ]
        if values:
            average = sum(values) / len(values)
            latest = values[-1]
            answer = (
                f"{metric.name}（{metric.code}）{start:%Y-%m} 至 {end:%Y-%m}："
                f"最近一期为 {latest:g}，区间均值为 {average:.2f}。"
            )
        else:
            answer = (
                f"{metric.name}（{metric.code}）在 {start:%Y-%m} 至 {end:%Y-%m} "
                "未查询到数据。"
            )
        if metric.formula:
            answer += f"口径：{metric.formula}。"
        elif metric.description:
            answer += f"口径：{metric.description}。"
        if metric.source_tables:
            answer += f"数据来源：{', '.join(metric.source_tables)}。"
        if dimensions:
            answer += f"分组维度：{', '.join(dimensions)}。"
        if data_source == "demo":
            answer += "（演示数据：Doris 未连接，仅用于功能验收。）"

        return {
            "kind": "metric",
            "answer": answer,
            "metric": QaMetricRef(
                code=metric.code,
                name=metric.name,
                formula=metric.formula,
                definition=metric.description,
            ),
            "sql": guarded,
            "columns": columns,
            "rows": matrix,
            "chart": chart,
            "citations": citations,
            "data_source": data_source,
        }

    def _knowledge_answer(
        self, question: str, citations: list[Citation]
    ) -> dict[str, Any]:
        if not citations:
            return {
                "kind": "unknown",
                "answer": "知识库中暂未找到相关资料，请补充文档或换一种问法。",
                "citations": [],
                "data_source": None,
            }
        lines = [
            f"[{index}] {citation.title}：{citation.content[:180]}"
            for index, citation in enumerate(citations, start=1)
        ]
        return {
            "kind": "knowledge",
            "answer": "根据平台知识库：\n" + "\n".join(lines),
            "citations": citations,
            "data_source": None,
        }

    def ask(self, payload: QaAskRequest, user: User) -> QaAnswer:
        session = self._get_or_create_session(payload.session_id, payload.question, user)
        citations = self._safe_citations(payload.question, user)
        metric = self._resolve_metric(self.db, payload.question)
        if metric is not None:
            dimensions = [
                dimension.code
                for dimension in metric.dimensions
                if dimension.name in payload.question
                or dimension.code in payload.question
            ][:1]
            fields = self._metric_answer(
                metric, payload.question, user, citations, dimensions
            )
        else:
            fields = self._knowledge_answer(payload.question, citations)

        if payload.use_llm:
            try:
                result = self.gateway.chat(
                    [
                        {
                            "role": "system",
                            "content": (
                                "你是数据中台问数助手。只基于给定的回答要点复述，"
                                "不得编造数字，使用简洁中文。"
                            ),
                        },
                        {
                            "role": "user",
                            "content": (
                                f"问题：{payload.question}\n"
                                f"回答要点：{fields['answer']}"
                            ),
                        },
                    ],
                    user=user,
                    max_tokens=400,
                )
                fields["answer"] = result.content
            except ApiError:
                pass

        user_message = QaMessage(
            session_id=session.id,
            role="user",
            content=payload.question,
            payload={},
        )
        assistant_message = QaMessage(
            session_id=session.id,
            role="assistant",
            content=str(fields["answer"]),
            payload={},
        )
        self.db.add(user_message)
        self.db.add(assistant_message)
        session.last_question_at = datetime.now(UTC)
        self.db.flush()
        answer_payload = jsonable_encoder(
            {
                key: value
                for key, value in fields.items()
                if key not in {"answer", "kind"}
            }
        )
        assistant_message.payload = answer_payload
        self.db.commit()
        self.db.refresh(assistant_message)
        return QaAnswer(
            session_id=session.id,
            message_id=assistant_message.id,
            **fields,
        )

    def ask_stream(self, payload: QaAskRequest, user: User) -> Iterator[str]:
        yield _sse("status", {"stage": "resolving"})
        try:
            answer = self.ask(payload, user)
        except ApiError as exc:
            yield _sse("error", {"code": exc.code, "message": exc.message})
            return
        yield _sse("answer", answer.model_dump(mode="json"))
        yield _sse("done", {"message_id": str(answer.message_id)})

    def messages_to_read(self, messages: list[QaMessage]) -> list[QaMessageRead]:
        return [QaMessageRead.model_validate(message) for message in messages]
