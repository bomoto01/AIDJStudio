"""SQLAlchemy ORM models for all 18 AI DJ STUDIO database tables."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), default="Chủ sở hữu Studio")
    role: Mapped[str] = mapped_column(String(32), default="owner", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    genre: Mapped[str] = mapped_column(String(64), default="vinahouse")
    target_bpm: Mapped[float] = mapped_column(Float, default=140.0)
    target_key: Mapped[str] = mapped_column(String(16), default="Am")
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    editor_state: Mapped[dict] = mapped_column(JSONType, default=dict)
    mixer_state: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    source_tracks: Mapped[list["SourceTrack"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    remix_versions: Mapped[list["RemixVersion"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    versions: Mapped[list["ProjectVersion"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class SourceTrack(Base):
    __tablename__ = "source_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    storage_provider: Mapped[str] = mapped_column(String(32), default="local")
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    sample_rate: Mapped[int] = mapped_column(Integer, default=44100)
    channels: Mapped[int] = mapped_column(Integer, default=2)
    waveform_peaks: Mapped[list] = mapped_column(JSONType, default=list)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="source_tracks")
    analyses: Mapped[list["AudioAnalysis"]] = relationship(back_populates="track", cascade="all, delete-orphan")
    stems: Mapped[list["Stem"]] = relationship(back_populates="track", cascade="all, delete-orphan")


class AudioAnalysis(Base):
    __tablename__ = "audio_analysis"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    track_id: Mapped[str] = mapped_column(String(36), ForeignKey("source_tracks.id", ondelete="CASCADE"), index=True)
    bpm: Mapped[float] = mapped_column(Float, nullable=False)
    musical_key: Mapped[str] = mapped_column(String(24), nullable=False)
    scale: Mapped[str] = mapped_column(String(16), default="minor")
    energy: Mapped[float] = mapped_column(Float, default=0.5)
    mood: Mapped[str] = mapped_column(String(64), default="Energetic")
    vocal_presence: Mapped[float] = mapped_column(Float, default=0.5)
    tempo_stability: Mapped[float] = mapped_column(Float, default=0.95)
    chords: Mapped[list] = mapped_column(JSONType, default=list)
    loudness_lufs: Mapped[float] = mapped_column(Float, default=-14.0)
    peak_db: Mapped[float] = mapped_column(Float, default=-1.0)
    bpm_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    key_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    beat_offset_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    is_bpm_manual: Mapped[bool] = mapped_column(Boolean, default=False)
    is_key_manual: Mapped[bool] = mapped_column(Boolean, default=False)
    analysis_meta: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    track: Mapped["SourceTrack"] = relationship(back_populates="analyses")
    segments: Mapped[list["SongStructureSegment"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")
    beat_maps: Mapped[list["BeatMap"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")


class SongStructureSegment(Base):
    __tablename__ = "song_structure_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    analysis_id: Mapped[str] = mapped_column(String(36), ForeignKey("audio_analysis.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(32), nullable=False)
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    energy_level: Mapped[float] = mapped_column(Float, default=0.5)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    analysis: Mapped["AudioAnalysis"] = relationship(back_populates="segments")


class BeatMap(Base):
    __tablename__ = "beat_maps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    analysis_id: Mapped[str] = mapped_column(String(36), ForeignKey("audio_analysis.id", ondelete="CASCADE"), index=True)
    beats: Mapped[list] = mapped_column(JSONType, default=list)
    downbeats: Mapped[list] = mapped_column(JSONType, default=list)
    bars: Mapped[list] = mapped_column(JSONType, default=list)
    phrases: Mapped[list] = mapped_column(JSONType, default=list)

    analysis: Mapped["AudioAnalysis"] = relationship(back_populates="beat_maps")


class Stem(Base):
    __tablename__ = "stems"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    track_id: Mapped[str] = mapped_column(String(36), ForeignKey("source_tracks.id", ondelete="CASCADE"), index=True)
    stem_type: Mapped[str] = mapped_column(String(32), nullable=False)  # vocal, drums, bass, other
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    provider: Mapped[str] = mapped_column(String(64), default="cloud_demucs")
    model_name: Mapped[str] = mapped_column(String(80), default="htdemucs")
    status: Mapped[str] = mapped_column(String(32), default="completed")
    processing_duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    track: Mapped["SourceTrack"] = relationship(back_populates="stems")


class AssetLicense(Base):
    __tablename__ = "asset_licenses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    spdx_id: Mapped[str] = mapped_column(String(64), default="CC0-1.0")
    commercial_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    attribution_required: Mapped[bool] = mapped_column(Boolean, default=False)
    source_url: Mapped[str] = mapped_column(String(512), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class BeatLibraryItem(Base):
    __tablename__ = "beat_library"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    genre: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bpm: Mapped[float] = mapped_column(Float, default=140.0, index=True)
    musical_key: Mapped[str] = mapped_column(String(16), default="Am", index=True)
    mood: Mapped[str] = mapped_column(String(48), default="Energetic")
    energy: Mapped[float] = mapped_column(Float, default=0.85)
    duration_seconds: Mapped[float] = mapped_column(Float, default=4.0)
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    license_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("asset_licenses.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SampleAsset(Base):
    __tablename__ = "sample_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(32), nullable=False)  # wav, midi, drum_pattern, bassline, melody
    genre: Mapped[str] = mapped_column(String(64), default="vinahouse")
    bpm: Mapped[float] = mapped_column(Float, default=140.0)
    musical_key: Mapped[str] = mapped_column(String(16), default="Am")
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    midi_data: Mapped[dict] = mapped_column(JSONType, default=dict)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    license_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("asset_licenses.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RemixVersion(Base):
    __tablename__ = "remix_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    source_track_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("source_tracks.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    genre: Mapped[str] = mapped_column(String(64), nullable=False)
    bpm: Mapped[float] = mapped_column(Float, default=140.0)
    musical_key: Mapped[str] = mapped_column(String(16), default="Am")
    energy: Mapped[float] = mapped_column(Float, default=0.85)
    target_duration_seconds: Mapped[float] = mapped_column(Float, default=64.0)
    vocal_mode: Mapped[str] = mapped_column(String(32), default="keep_vocal")
    melody_mode: Mapped[str] = mapped_column(String(32), default="ai_lead")
    output_storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    output_duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    waveform_peaks: Mapped[list] = mapped_column(JSONType, default=list)
    config: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="remix_versions")
    tracks: Mapped[list["RemixTrack"]] = relationship(back_populates="remix_version", cascade="all, delete-orphan")
    sections: Mapped[list["ArrangementSection"]] = relationship(back_populates="remix_version", cascade="all, delete-orphan")


class RemixTrack(Base):
    __tablename__ = "remix_tracks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    remix_version_id: Mapped[str] = mapped_column(String(36), ForeignKey("remix_versions.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)  # vocal, drums, bass, lead, fx
    volume: Mapped[float] = mapped_column(Float, default=0.85)
    pan: Mapped[float] = mapped_column(Float, default=0.0)
    muted: Mapped[bool] = mapped_column(Boolean, default=False)
    solo: Mapped[bool] = mapped_column(Boolean, default=False)
    effects: Mapped[dict] = mapped_column(JSONType, default=dict)
    clips: Mapped[list] = mapped_column(JSONType, default=list)

    remix_version: Mapped["RemixVersion"] = relationship(back_populates="tracks")


class ArrangementSection(Base):
    __tablename__ = "arrangement_sections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    remix_version_id: Mapped[str] = mapped_column(String(36), ForeignKey("remix_versions.id", ondelete="CASCADE"), index=True)
    section_type: Mapped[str] = mapped_column(String(32), nullable=False)  # Intro, Build-up, Drop 1, Break, Drop 2, Outro
    bars: Mapped[int] = mapped_column(Integer, default=16)
    start_bar: Mapped[int] = mapped_column(Integer, default=1)
    energy: Mapped[float] = mapped_column(Float, default=0.7)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    remix_version: Mapped["RemixVersion"] = relationship(back_populates="sections")


class AudioJob(Base):
    __tablename__ = "audio_jobs"
    __table_args__ = (
        Index("ix_audio_jobs_status_created", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    job_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    payload: Mapped[dict] = mapped_column(JSONType, default=dict)
    result: Mapped[dict] = mapped_column(JSONType, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retries: Mapped[int] = mapped_column(Integer, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, default=3)
    current_stage: Mapped[str] = mapped_column(String(80), default="queued")
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ProjectVersion(Base):
    __tablename__ = "project_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_project_version_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(160), default="Autosave")
    snapshot: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    project: Mapped["Project"] = relationship(back_populates="versions")


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    value: Mapped[dict] = mapped_column(JSONType, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class UsageLog(Base):
    __tablename__ = "usage_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), default="api")
    bytes_delta: Mapped[int] = mapped_column(BigInteger, default=0)
    meta: Mapped[dict] = mapped_column(JSONType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExportFile(Base):
    __tablename__ = "export_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    remix_version_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("remix_versions.id", ondelete="SET NULL"))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)  # mp3, wav
    quality: Mapped[str] = mapped_column(String(32), default="320kbps")  # 320kbps, 16bit, 24bit
    sample_rate: Mapped[int] = mapped_column(Integer, default=44100)
    normalized: Mapped[bool] = mapped_column(Boolean, default=True)
    mastering_preset: Mapped[str] = mapped_column(String(48), default="club_loud")
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AssistantConversation(Base):
    __tablename__ = "assistant_conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200), default="Phiên AI Producer")
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    messages: Mapped[list["AssistantMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="AssistantMessage.created_at.asc()"
    )


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"
    __table_args__ = (
        Index("ix_assistant_messages_conv_created", "conversation_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("assistant_conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), default="deterministic")
    structured_actions: Mapped[list] = mapped_column(JSONType, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    conversation: Mapped["AssistantConversation"] = relationship(back_populates="messages")


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"

    worker_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default="idle")
    current_job_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    last_heartbeat: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    meta: Mapped[dict] = mapped_column(JSONType, default=dict)
