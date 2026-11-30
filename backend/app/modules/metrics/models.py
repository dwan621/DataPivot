import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Table, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

metric_dimensions = Table(
    "metric_dimensions",
    Base.metadata,
    Column(
        "metric_id",
        UUID(as_uuid=True),
        ForeignKey("metrics.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "dimension_id",
        UUID(as_uuid=True),
        ForeignKey("dimensions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Metric(Base, TimestampMixin):
    __tablename__ = "metrics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False, default="atomic")
    description: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    formula: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    sql_template: Mapped[str] = mapped_column(Text, nullable=False)
    source_tables: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    owner: Mapped[str | None] = mapped_column(String(128), nullable=True)
    certification: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")

    dimensions: Mapped[list["Dimension"]] = relationship(
        secondary=metric_dimensions, lazy="selectin"
    )


class MetricVersion(Base):
    __tablename__ = "metric_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    metric_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("metrics.id", ondelete="CASCADE"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    formula: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    sql_template: Mapped[str] = mapped_column(Text, nullable=False)
    source_tables: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    changelog: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )


class Dimension(Base, TimestampMixin):
    __tablename__ = "dimensions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    source_table: Mapped[str] = mapped_column(String(128), nullable=False)
    source_column: Mapped[str] = mapped_column(String(128), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False, default="string")
    description: Mapped[str | None] = mapped_column(String(512), nullable=True)


class MetricSource(Base):
    __tablename__ = "metric_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    metric_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("metrics.id", ondelete="CASCADE"), nullable=False
    )
    table_name: Mapped[str] = mapped_column(String(128), nullable=False)
    column_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="measure")


class SemanticJoin(Base):
    __tablename__ = "semantic_joins"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    left_table: Mapped[str] = mapped_column(String(128), nullable=False)
    left_column: Mapped[str] = mapped_column(String(128), nullable=False)
    right_table: Mapped[str] = mapped_column(String(128), nullable=False)
    right_column: Mapped[str] = mapped_column(String(128), nullable=False)
    join_type: Mapped[str] = mapped_column(String(16), nullable=False, default="inner")
    description: Mapped[str | None] = mapped_column(String(512), nullable=True)
