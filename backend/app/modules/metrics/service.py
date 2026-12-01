from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.integrations.doris import DorisClient
from app.integrations.sql_guard import validate_readonly
from app.models import User
from app.modules.metrics.models import Dimension, Metric, MetricVersion
from app.modules.metrics.query import build_metric_sql
from app.modules.metrics.schemas import (
    DimensionCreate,
    MetricCreate,
    MetricQueryRequest,
    MetricQueryResponse,
    MetricVersionCreate,
)
from app.modules.policy.service import PolicyService


class MetricService:
    def __init__(self, db: Session, doris: DorisClient) -> None:
        self.db = db
        self.doris = doris

    def create_dimension(self, payload: DimensionCreate) -> Dimension:
        if self.db.scalar(select(Dimension).where(Dimension.code == payload.code)):
            raise ApiError("conflict", "维度编码已存在", status_code=409)
        dimension = Dimension(
            code=payload.code,
            name=payload.name,
            source_table=payload.source_table,
            source_column=payload.source_column,
            type=payload.type,
            description=payload.description,
        )
        self.db.add(dimension)
        self.db.commit()
        self.db.refresh(dimension)
        return dimension

    def list_dimensions(self) -> list[Dimension]:
        return list(self.db.scalars(select(Dimension).order_by(Dimension.code)))

    def create_metric(self, payload: MetricCreate) -> Metric:
        if self.db.scalar(select(Metric).where(Metric.code == payload.code)):
            raise ApiError("conflict", "指标编码已存在", status_code=409)
        dimensions = []
        if payload.dimensions:
            dimensions = list(
                self.db.scalars(
                    select(Dimension).where(Dimension.code.in_(payload.dimensions))
                )
            )
            if len(dimensions) != len(set(payload.dimensions)):
                raise ApiError("invalid_dimensions", "存在未知维度", status_code=400)
        metric = Metric(
            code=payload.code,
            name=payload.name,
            type=payload.type,
            description=payload.description,
            formula=payload.formula,
            sql_template=payload.sql_template,
            source_tables=payload.source_tables,
            owner=payload.owner,
            certification="draft",
            current_version=1,
            status="active",
        )
        metric.dimensions = dimensions
        self.db.add(metric)
        self.db.flush()
        self.db.add(
            MetricVersion(
                metric_id=metric.id,
                version=1,
                formula=metric.formula,
                sql_template=metric.sql_template,
                source_tables=metric.source_tables,
                changelog="initial version",
            )
        )
        self.db.commit()
        self.db.refresh(metric)
        return metric

    def get_metric(self, code: str) -> Metric:
        metric = self.db.scalar(select(Metric).where(Metric.code == code))
        if metric is None:
            raise ApiError("not_found", "指标不存在", status_code=404)
        return metric

    def list_metrics(self, limit: int, offset: int) -> tuple[list[Metric], int]:
        total = int(self.db.scalar(select(func.count()).select_from(Metric)) or 0)
        items = list(
            self.db.scalars(
                select(Metric).order_by(Metric.code).offset(offset).limit(limit)
            )
        )
        return items, total

    def create_version(self, code: str, payload: MetricVersionCreate) -> MetricVersion:
        metric = self.get_metric(code)
        next_version = metric.current_version + 1
        version = MetricVersion(
            metric_id=metric.id,
            version=next_version,
            formula=payload.formula,
            sql_template=payload.sql_template,
            source_tables=payload.source_tables,
            changelog=payload.changelog,
        )
        metric.current_version = next_version
        metric.formula = payload.formula
        metric.sql_template = payload.sql_template
        metric.source_tables = payload.source_tables
        self.db.add(version)
        self.db.commit()
        self.db.refresh(version)
        return version

    def query(
        self, code: str, request: MetricQueryRequest, user: User | None = None
    ) -> MetricQueryResponse:
        metric = self.get_metric(code)
        masks = (
            PolicyService(self.db).authorize(user, set(metric.source_tables))
            if user is not None
            else {}
        )
        sql, params = build_metric_sql(
            metric,
            request.dimensions,
            request.filters,
            request.start,
            request.end,
        )
        guarded = validate_readonly(sql, set(metric.source_tables))
        rows = self.doris.execute(guarded, params)
        columns = list(rows[0].keys()) if rows else []
        matrix = [[row[column] for column in columns] for row in rows]
        return MetricQueryResponse(
            columns=columns,
            rows=PolicyService.mask_rows(columns, matrix, masks),
            sql=guarded,
        )
