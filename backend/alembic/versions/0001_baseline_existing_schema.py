"""baseline: existing albaranes schema

Revision ID: 0001
Revises:
Create Date: 2026-09-10

This migration holds the REAL ``CREATE TABLE albaranes`` DDL so that empty
databases (local Docker Compose, CI) reproduce a faithful schema. Production is
brought to this revision via ``alembic stamp 0001`` (NEVER ``upgrade``) — the
live table is never created, altered, or dropped by this migration.

HAND-REVIEW: column types reflect the owner's information_schema dump.
``gen_random_uuid()`` requires the pgcrypto extension (enabled by default on
Supabase).
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.create_table(
        "albaranes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("remitente", sa.Text(), nullable=False),
        sa.Column("departamento_remitente", sa.Text(), nullable=True),
        sa.Column("destinatario", sa.Text(), nullable=False),
        sa.Column("departamento_destinatario", sa.Text(), nullable=True),
        sa.Column("mercancia", sa.Text(), nullable=True),
        sa.Column("bultos", sa.Integer(), nullable=True),
        sa.Column("kilos", sa.Numeric(), nullable=True),
        sa.Column("expedicion", sa.Text(), nullable=True),
        sa.Column("tipo_envio", sa.Text(), nullable=True),
        sa.Column(
            "hospital",
            sa.Text(),
            nullable=False,
            server_default=sa.text("'H. Alicante'::text"),
        ),
        sa.Column("hoja", sa.Text(), nullable=True),
        sa.Column("codigo_tipo", sa.Text(), nullable=True),
        sa.Column(
            "confianza_ocr",
            sa.Text(),
            nullable=True,
            server_default=sa.text("'alta'::text"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=True,
            server_default=sa.text("now()"),
        ),
    )


def downgrade() -> None:
    op.drop_table("albaranes")
