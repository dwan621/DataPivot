"""M5 metadata management: metamodel packages, models and relations

Revision ID: 0014
Revises: 0013
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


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
        "metamodel_packages",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("parent_id", UUID, nullable=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["metamodel_packages.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_metamodel_packages_code", "metamodel_packages", ["code"])
    op.create_index(
        "ix_metamodel_packages_parent_id", "metamodel_packages", ["parent_id"]
    )

    op.create_table(
        "metamodels",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("package_id", UUID, nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("is_abstract", sa.Boolean(), nullable=False),
        sa.Column("show_children", sa.Boolean(), nullable=False),
        sa.Column("is_hanging", sa.Boolean(), nullable=False),
        sa.Column("icon", sa.String(64), nullable=True),
        sa.Column("description", sa.String(512), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(
            ["package_id"], ["metamodel_packages.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_metamodels_code", "metamodels", ["code"])
    op.create_index("ix_metamodels_package_id", "metamodels", ["package_id"])

    op.create_table(
        "metamodel_relations",
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("metamodel_id", UUID, nullable=False),
        sa.Column("relation_type", sa.String(16), nullable=False),
        sa.Column("target_metamodel_id", UUID, nullable=False),
        sa.Column("description", sa.String(512), nullable=True),
        sa.ForeignKeyConstraint(["metamodel_id"], ["metamodels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["target_metamodel_id"], ["metamodels.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_metamodel_relations_metamodel_id", "metamodel_relations", ["metamodel_id"]
    )


def downgrade() -> None:
    op.drop_table("metamodel_relations")
    op.drop_table("metamodels")
    op.drop_table("metamodel_packages")
