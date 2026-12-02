"""Baseline schema matching existing 18 tables.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-03 00:45:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Baseline reflects the 18 tables created by initial SQLAlchemy metadata.
    # For a fresh empty database, use Base.metadata.create_all or subsequent migrations.
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())
    if "profiles" not in existing:
        from app.core.database import Base
        import app.models.entities  # noqa: F401
        Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    pass
