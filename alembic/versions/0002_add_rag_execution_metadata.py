"""Add RAG execution metadata to assistant messages.

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("rag_route", sa.String(32)))
    op.add_column("messages", sa.Column("generation_duration_ms", sa.Integer()))


def downgrade() -> None:
    op.drop_column("messages", "generation_duration_ms")
    op.drop_column("messages", "rag_route")
