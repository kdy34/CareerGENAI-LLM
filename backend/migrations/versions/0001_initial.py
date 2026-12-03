"""Initial schema: analyses (capability IDs, expiry) and rate-limit buckets, with RLS.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-03
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    is_pg = op.get_bind().dialect.name == "postgresql"
    json_type = postgresql.JSONB() if is_pg else sa.JSON()

    op.create_table(
        "analyses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("target_role", sa.String(120), nullable=False),
        sa.Column("requirements_source", sa.String(20), nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=False),
        sa.Column("result", json_type, nullable=False),
        sa.Column("model", sa.String(80), nullable=False),
        sa.Column("prompt_version", sa.String(40), nullable=False),
        sa.Column("is_fallback", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("delete_token_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("score BETWEEN 0 AND 100", name="ck_analyses_score_range"),
    )
    op.create_index("ix_analyses_expires_at", "analyses", ["expires_at"])

    op.create_table(
        "rate_limit_buckets",
        sa.Column("key", sa.String(120), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("key", "window_start"),
    )

    if is_pg:
        # Only the backend's privileged role may access these tables; Supabase's public REST
        # API (anon/authenticated roles) gets nothing because no policies exist.
        for table in ("analyses", "rate_limit_buckets", "alembic_version"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("rate_limit_buckets")
    op.drop_index("ix_analyses_expires_at", table_name="analyses")
    op.drop_table("analyses")
