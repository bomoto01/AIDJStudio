"""M4 job lifecycle fields and worker_heartbeats table.

Revision ID: 0003_m4_job_worker
Revises: 0002_normalize_and_assistant
Create Date: 2026-12-03 01:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_m4_job_worker"
down_revision: Union[str, None] = "0002_normalize_and_assistant"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    inspector = sa.inspect(bind)
    job_cols = {c["name"] for c in inspector.get_columns("audio_jobs")}

    if "max_retries" not in job_cols:
        op.add_column("audio_jobs", sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"))
    if "current_stage" not in job_cols:
        op.add_column("audio_jobs", sa.Column("current_stage", sa.String(80), nullable=False, server_default="queued"))
    if "next_retry_at" not in job_cols:
        op.add_column("audio_jobs", sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True))
    if "worker_id" not in job_cols:
        op.add_column("audio_jobs", sa.Column("worker_id", sa.String(80), nullable=True))
        op.create_index("ix_audio_jobs_worker_id", "audio_jobs", ["worker_id"])

    existing_tables = set(inspector.get_table_names())
    json_type = postgresql.JSONB(astext_type=sa.Text()) if dialect == "postgresql" else sa.JSON()
    if "worker_heartbeats" not in existing_tables:
        op.create_table(
            "worker_heartbeats",
            sa.Column("worker_id", sa.String(80), primary_key=True),
            sa.Column("status", sa.String(32), nullable=False, server_default="idle"),
            sa.Column("current_job_id", sa.String(36), nullable=True),
            sa.Column("last_heartbeat", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("meta", json_type, nullable=False, server_default="{}"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "worker_heartbeats" in existing_tables:
        op.drop_table("worker_heartbeats")

    job_cols = {c["name"] for c in inspector.get_columns("audio_jobs")}
    if "worker_id" in job_cols:
        op.drop_index("ix_audio_jobs_worker_id", table_name="audio_jobs")
        op.drop_column("audio_jobs", "worker_id")
    if "next_retry_at" in job_cols:
        op.drop_column("audio_jobs", "next_retry_at")
    if "current_stage" in job_cols:
        op.drop_column("audio_jobs", "current_stage")
    if "max_retries" in job_cols:
        op.drop_column("audio_jobs", "max_retries")
