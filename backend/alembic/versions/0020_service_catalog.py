"""M11 data services: directories, applications, subscriptions and push

Revision ID: 0020
Revises: 0019
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020"
down_revision: str | None = "0019"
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
        "service_directories",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("parent_id", UUID, nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["service_directories.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )

    op.add_column("data_apis", sa.Column("directory_id", UUID, nullable=True))
    op.add_column(
        "data_apis",
        sa.Column("mode", sa.String(16), nullable=False, server_default="script"),
    )
    op.add_column("data_apis", sa.Column("asset_id", UUID, nullable=True))
    op.add_column("data_apis", sa.Column("request_path", sa.String(128), nullable=True))
    op.add_column(
        "data_apis",
        sa.Column("response_mode", sa.String(16), nullable=False, server_default="list"),
    )
    op.add_column(
        "data_apis",
        sa.Column("field_format", sa.String(16), nullable=False, server_default="default"),
    )
    op.add_column(
        "data_apis", sa.Column("request_fields", JSONB, nullable=False, server_default="[]")
    )
    op.add_column(
        "data_apis", sa.Column("response_fields", JSONB, nullable=False, server_default="[]")
    )
    op.add_column(
        "data_apis", sa.Column("pagination", JSONB, nullable=False, server_default="{}")
    )
    op.add_column(
        "data_apis", sa.Column("variables", JSONB, nullable=False, server_default="{}")
    )
    op.add_column(
        "data_apis",
        sa.Column("review_status", sa.String(16), nullable=False, server_default="draft"),
    )
    op.add_column(
        "data_apis",
        sa.Column("publish_status", sa.String(16), nullable=False, server_default="offline"),
    )
    op.create_foreign_key(
        "fk_data_apis_directory",
        "data_apis",
        "service_directories",
        ["directory_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "applications",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("app_key", sa.String(64), nullable=False),
        sa.Column("app_secret_hash", sa.String(128), nullable=False),
        sa.Column("owner", sa.String(128), nullable=True),
        sa.Column("department_id", UUID, nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("app_key"),
    )
    op.create_table(
        "api_subscriptions",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("api_id", UUID, nullable=False),
        sa.Column("application_id", UUID, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(512), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["api_id"], ["data_apis.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["application_id"], ["applications.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "push_applications",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("applicant_id", UUID, nullable=False),
        sa.Column("source_datasource_id", UUID, nullable=True),
        sa.Column("source_table", sa.String(128), nullable=False),
        sa.Column("target_application_id", UUID, nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(512), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["applicant_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "push_tasks",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("push_application_id", UUID, nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("schedule_cron", sa.String(64), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["push_application_id"], ["push_applications.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "push_deliveries",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("push_task_id", UUID, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("rows", sa.Integer(), nullable=False),
        sa.Column("target_system", sa.String(128), nullable=True),
        sa.Column("payload_preview", sa.String(512), nullable=True),
        sa.Column("error", sa.String(512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["push_task_id"], ["push_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("push_deliveries")
    op.drop_table("push_tasks")
    op.drop_table("push_applications")
    op.drop_table("api_subscriptions")
    op.drop_table("applications")
    op.drop_constraint("fk_data_apis_directory", "data_apis", type_="foreignkey")
    for column in (
        "publish_status",
        "review_status",
        "variables",
        "pagination",
        "response_fields",
        "request_fields",
        "field_format",
        "response_mode",
        "request_path",
        "asset_id",
        "mode",
        "directory_id",
    ):
        op.drop_column("data_apis", column)
    op.drop_table("service_directories")
