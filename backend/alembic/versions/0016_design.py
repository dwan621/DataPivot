"""M7 design: theme domains, table layers and logical/physical models

Revision ID: 0016
Revises: 0015
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)
JSONB = postgresql.JSONB()


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    op.create_table(
        "theme_domain_layers",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("custom_attributes", JSONB, nullable=False),
        sa.Column("locked", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "theme_domains",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("parent_id", UUID, nullable=True),
        sa.Column("layer_id", UUID, nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("attributes", JSONB, nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["parent_id"], ["theme_domains.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["layer_id"], ["theme_domain_layers.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_theme_domains_code", "theme_domains", ["code"])
    op.create_index("ix_theme_domains_parent_id", "theme_domains", ["parent_id"])
    op.create_table(
        "table_layers",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("code", sa.String(16), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("data_lake_id", UUID, nullable=True),
        sa.Column("locked", sa.Boolean(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["data_lake_id"], ["data_lakes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "design_models",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("model_type", sa.String(16), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("source_model_id", UUID, nullable=True),
        sa.Column("layer_id", UUID, nullable=True),
        sa.Column("data_lake_id", UUID, nullable=True),
        sa.Column("table_name", sa.String(128), nullable=True),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("owner", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("attributes", JSONB, nullable=False),
        sa.Column("indexes", JSONB, nullable=False),
        sa.Column("relations", JSONB, nullable=False),
        sa.Column("ddl", sa.Text(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["layer_id"], ["table_layers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["data_lake_id"], ["data_lakes.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_design_models_code", "design_models", ["code"])
    op.create_index("ix_design_models_model_type", "design_models", ["model_type"])
    op.execute(
        "INSERT INTO theme_domain_layers (id, level, code, name, custom_attributes, locked) VALUES "
        "(gen_random_uuid(), 1, 'L1', '主题域分组', '[]', true), "
        "(gen_random_uuid(), 2, 'L2', '主题域', '[]', true), "
        "(gen_random_uuid(), 3, 'L3', '业务对象', '[]', true)"
    )
    op.execute(
        "INSERT INTO table_layers (id, code, name, description, sort_order, locked) VALUES "
        "(gen_random_uuid(), 'ODS', '贴源数据层', '原始数据', 1, true), "
        "(gen_random_uuid(), 'DWD', '数据明细层', '明细数据', 2, true), "
        "(gen_random_uuid(), 'DWS', '数据服务层', '汇总数据', 3, true), "
        "(gen_random_uuid(), 'DWM', '标签数据层', '标签数据', 4, true), "
        "(gen_random_uuid(), 'APP', '应用数据层', '应用结果', 5, true)"
    )


def downgrade() -> None:
    op.drop_table("design_models")
    op.drop_table("table_layers")
    op.drop_table("theme_domains")
    op.drop_table("theme_domain_layers")
