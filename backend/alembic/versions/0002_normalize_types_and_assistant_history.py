"""Normalize BigInteger, JSONB on PostgreSQL, job timestamps, and add AI Assistant persistence tables.

Revision ID: 0002_normalize_and_assistant
Revises: 0001_baseline
Create Date: 2026-12-03 00:50:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_normalize_and_assistant"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_COLUMNS = [
    ("projects", "editor_state"),
    ("projects", "mixer_state"),
    ("source_tracks", "waveform_peaks"),
    ("audio_analysis", "chords"),
    ("beat_maps", "beats"),
    ("beat_maps", "downbeats"),
    ("beat_maps", "bars"),
    ("beat_maps", "phrases"),
    ("sample_assets", "midi_data"),
    ("remix_versions", "waveform_peaks"),
    ("remix_versions", "config"),
    ("remix_tracks", "effects"),
    ("remix_tracks", "clips"),
    ("audio_jobs", "payload"),
    ("audio_jobs", "result"),
    ("project_versions", "snapshot"),
    ("app_settings", "value"),
    ("usage_logs", "meta"),
]

BIGINT_COLUMNS = [
    ("source_tracks", "file_size_bytes", False),
    ("stems", "file_size_bytes", True),
    ("sample_assets", "file_size_bytes", True),
    ("export_files", "file_size_bytes", True),
    ("usage_logs", "bytes_delta", True),
]


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    inspector = sa.inspect(bind)

    # 1. BigInteger normalization
    if dialect == "postgresql":
        for table, col, nullable in BIGINT_COLUMNS:
            op.alter_column(table, col, type_=sa.BigInteger(), existing_type=sa.Integer(), existing_nullable=nullable)
        # 2. JSON -> JSONB on PostgreSQL
        for table, col in JSON_COLUMNS:
            op.execute(sa.text(f'ALTER TABLE "{table}" ALTER COLUMN "{col}" TYPE JSONB USING "{col}"::jsonb'))

    # 3. Job timestamps
    job_cols = {c["name"] for c in inspector.get_columns("audio_jobs")}
    if "started_at" not in job_cols:
        op.add_column("audio_jobs", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    if "completed_at" not in job_cols:
        op.add_column("audio_jobs", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))

    # 4. AI Assistant persistence tables
    existing_tables = set(inspector.get_table_names())
    json_type = postgresql.JSONB(astext_type=sa.Text()) if dialect == "postgresql" else sa.JSON()

    if "assistant_conversations" not in existing_tables:
        op.create_table(
            "assistant_conversations",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True),
            sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=True),
            sa.Column("title", sa.String(200), nullable=False, server_default="Phiên AI Producer"),
            sa.Column("status", sa.String(32), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_assistant_conversations_user_id", "assistant_conversations", ["user_id"])
        op.create_index("ix_assistant_conversations_project_id", "assistant_conversations", ["project_id"])

    if "assistant_messages" not in existing_tables:
        op.create_table(
            "assistant_messages",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column(
                "conversation_id",
                sa.String(36),
                sa.ForeignKey("assistant_conversations.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("role", sa.String(24), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("model_name", sa.String(120), nullable=False, server_default="deterministic"),
            sa.Column("structured_actions", json_type, nullable=False, server_default="[]"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
        op.create_index("ix_assistant_messages_conversation_id", "assistant_messages", ["conversation_id"])
        op.create_index("ix_assistant_messages_conv_created", "assistant_messages", ["conversation_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "assistant_messages" in existing_tables:
        op.drop_table("assistant_messages")
    if "assistant_conversations" in existing_tables:
        op.drop_table("assistant_conversations")

    job_cols = {c["name"] for c in inspector.get_columns("audio_jobs")}
    if "completed_at" in job_cols:
        op.drop_column("audio_jobs", "completed_at")
    if "started_at" in job_cols:
        op.drop_column("audio_jobs", "started_at")

    if dialect == "postgresql":
        for table, col in JSON_COLUMNS:
            op.execute(sa.text(f'ALTER TABLE "{table}" ALTER COLUMN "{col}" TYPE JSON USING "{col}"::json'))
        for table, col, nullable in BIGINT_COLUMNS:
            op.alter_column(table, col, type_=sa.Integer(), existing_type=sa.BigInteger(), existing_nullable=nullable)
