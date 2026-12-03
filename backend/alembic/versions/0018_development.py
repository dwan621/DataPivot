"""M9 data development: resource library and data exploration

Revision ID: 0018
Revises: 0017
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
UUID = postgresql.UUID(as_uuid=True)


def _timestamps():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "resource_folders",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("parent_id", UUID, nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("folder_type", sa.String(16), nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["parent_id"], ["resource_folders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "resource_files",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("folder_id", UUID, nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("file_type", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("object_key", sa.String(512), nullable=True),
        sa.Column("description", sa.String(512), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["folder_id"], ["resource_folders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "udf_functions",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("folder_id", UUID, nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("class_name", sa.String(255), nullable=False),
        sa.Column("jar_file_id", UUID, nullable=True),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["folder_id"], ["resource_folders.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "exploration_runs",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", UUID, nullable=True),
        sa.Column("sql", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False),
        sa.Column("elapsed_ms", sa.Integer(), nullable=False),
        sa.Column("error", sa.String(1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("exploration_runs")
    op.drop_table("udf_functions")
    op.drop_table("resource_files")
    op.drop_table("resource_folders")
