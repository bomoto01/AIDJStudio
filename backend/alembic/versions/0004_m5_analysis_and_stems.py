"""M5 analysis confidence/manual override fields and stem separation metadata.

Revision ID: 0004_m5_analysis_stems
Revises: 0003_m4_job_worker
Create Date: 2026-12-03 01:15:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_m5_analysis_stems"
down_revision: Union[str, None] = "0003_m4_job_worker"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    inspector = sa.inspect(bind)
    json_type = postgresql.JSONB(astext_type=sa.Text()) if dialect == "postgresql" else sa.JSON()

    an_cols = {c["name"] for c in inspector.get_columns("audio_analysis")}
    if "bpm_confidence" not in an_cols:
        op.add_column("audio_analysis", sa.Column("bpm_confidence", sa.Float(), nullable=False, server_default="0.0"))
    if "key_confidence" not in an_cols:
        op.add_column("audio_analysis", sa.Column("key_confidence", sa.Float(), nullable=False, server_default="0.0"))
    if "beat_offset_seconds" not in an_cols:
        op.add_column("audio_analysis", sa.Column("beat_offset_seconds", sa.Float(), nullable=False, server_default="0.0"))
    if "is_bpm_manual" not in an_cols:
        op.add_column("audio_analysis", sa.Column("is_bpm_manual", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "is_key_manual" not in an_cols:
        op.add_column("audio_analysis", sa.Column("is_key_manual", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "analysis_meta" not in an_cols:
        op.add_column("audio_analysis", sa.Column("analysis_meta", json_type, nullable=False, server_default="{}"))

    st_cols = {c["name"] for c in inspector.get_columns("stems")}
    if "model_name" not in st_cols:
        op.add_column("stems", sa.Column("model_name", sa.String(80), nullable=False, server_default="htdemucs"))
    if "processing_duration_seconds" not in st_cols:
        op.add_column("stems", sa.Column("processing_duration_seconds", sa.Float(), nullable=False, server_default="0.0"))
    if "error_message" not in st_cols:
        op.add_column("stems", sa.Column("error_message", sa.Text(), nullable=True))
    if "completed_at" not in st_cols:
        op.add_column("stems", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    st_cols = {c["name"] for c in inspector.get_columns("stems")}
    for col in ("completed_at", "error_message", "processing_duration_seconds", "model_name"):
        if col in st_cols:
            op.drop_column("stems", col)

    an_cols = {c["name"] for c in inspector.get_columns("audio_analysis")}
    for col in ("analysis_meta", "is_key_manual", "is_bpm_manual", "beat_offset_seconds", "key_confidence", "bpm_confidence"):
        if col in an_cols:
            op.drop_column("audio_analysis", col)
