"""Pydantic v2 request and response schemas for AI DJ STUDIO."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    owner_email: str
    expires_in_minutes: int


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    genre: str = "vinahouse"
    target_bpm: float = Field(default=140.0, ge=60.0, le=200.0)
    target_key: str = "Am"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    genre: str | None = None
    target_bpm: float | None = Field(default=None, ge=60.0, le=200.0)
    target_key: str | None = None
    is_archived: bool | None = None
    editor_state: dict[str, Any] | None = None
    mixer_state: dict[str, Any] | None = None


class ProjectSnapshotRequest(BaseModel):
    label: str = "Manual Snapshot"


class SegmentUpdate(BaseModel):
    id: str | None = None
    label: str
    start_time: float = Field(ge=0.0)
    end_time: float = Field(gt=0.0)
    energy_level: float = Field(default=0.5, ge=0.0, le=1.0)


class GenerateMusicRequest(BaseModel):
    project_id: str | None = None
    name: str = "AI Pattern"
    gen_type: Literal["drum_pattern", "bassline", "melody", "chord_progression", "arpeggio", "full_beat"] = "full_beat"
    genre: str = "vinahouse"
    bpm: float = Field(default=140.0, ge=60.0, le=200.0)
    musical_key: str = "Am"
    bars: int = Field(default=4, ge=1, le=32)
    render_audio: bool = True
    seed: int | None = Field(default=None, ge=0, le=2147483647)
    swing: float = Field(default=0.0, ge=0.0, le=0.5)
    velocity: int = Field(default=105, ge=20, le=127)
    quantize: Literal["1/4", "1/8", "1/16"] = "1/16"
    time_signature: Literal["4/4", "3/4", "6/8"] = "4/4"
    include_percussion: bool = True


class RemixCreateRequest(BaseModel):
    project_id: str
    source_track_id: str | None = None
    name: str = "Vinahouse Remix v1"
    genre: str = "vinahouse"
    bpm: float = Field(default=140.0, ge=60.0, le=200.0)
    musical_key: str = "Am"
    energy: float = Field(default=0.85, ge=0.1, le=1.0)
    target_duration_seconds: float = Field(default=32.0, ge=8.0, le=300.0)
    vocal_mode: Literal["keep_vocal", "chop_vocal", "instrumental"] = "keep_vocal"
    melody_mode: Literal["ai_lead", "supersaw", "pluck", "original"] = "ai_lead"
    arrangement: list[dict[str, Any]] | None = None
    beat_library_id: str | None = None


class ArrangementUpdateRequest(BaseModel):
    sections: list[dict[str, Any]]
    create_new_version: bool = False
    new_version_name: str | None = None


class MasteringRequest(BaseModel):
    project_id: str
    track_id: str | None = None
    remix_version_id: str | None = None
    mode: Literal["auto", "manual"] = "auto"
    preset: Literal["club_loud", "streaming_balanced", "vinahouse_punch", "warm_analog"] = "club_loud"
    target_lufs: float = Field(default=-9.0, ge=-24.0, le=-5.0)
    eq_low_db: float = Field(default=0.0, ge=-12.0, le=12.0)
    eq_mid_db: float = Field(default=0.0, ge=-12.0, le=12.0)
    eq_high_db: float = Field(default=0.0, ge=-12.0, le=12.0)
    limiter_ceiling_db: float = Field(default=-0.3, ge=-3.0, le=0.0)


class ExportRequest(BaseModel):
    project_id: str
    remix_version_id: str | None = None
    source_track_id: str | None = None
    format: Literal["mp3", "wav", "flac"] = "mp3"
    quality: Literal["320kbps", "16bit", "24bit", "lossless"] = "320kbps"
    sample_rate: Literal[44100, 48000] = 44100
    channels: Literal["stereo", "mono"] = "stereo"
    normalize: bool = True
    mastering_preset: str = "club"
    bypass_mastering: bool = False
    title_metadata: str = ""
    artist_metadata: str = "AI DJ STUDIO"


class AssistantChatRequest(BaseModel):
    project_id: str
    prompt: str = Field(min_length=1, max_length=1000)
    auto_execute: bool = False


class AssistantExecuteRequest(BaseModel):
    project_id: str
    actions: list[dict[str, Any]]


class SettingsUpdateRequest(BaseModel):
    settings: dict[str, Any]


class TrackImportUrlRequest(BaseModel):
    project_id: str
    url: str = Field(min_length=8, max_length=1024)
    title: str = ""


class TrackSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class EditorClipRenderConfig(BaseModel):
    id: str
    label: str = ""
    source_type: Literal["source_track", "remix_version", "sample_asset"] = "remix_version"
    source_id: str
    clip_start: float = Field(default=0.0, ge=0.0)
    clip_end: float = Field(default=0.0, ge=0.0)
    timeline_position: float = Field(default=0.0, ge=0.0)
    duration: float = Field(default=4.0, gt=0.0)


class EditorTrackRenderConfig(BaseModel):
    track_id: str
    name: str
    volume: float = Field(default=0.85, ge=0.0, le=2.0)
    pan: float = Field(default=0.0, ge=-1.0, le=1.0)
    muted: bool = False
    solo: bool = False
    fade_in: float = Field(default=0.0, ge=0.0, le=30.0)
    fade_out: float = Field(default=0.0, ge=0.0, le=30.0)
    clips: list[EditorClipRenderConfig] = Field(default_factory=list)


class EditorRenderRequest(BaseModel):
    project_id: str
    output_format: Literal["mp3", "wav"] = "wav"
    tracks: list[EditorTrackRenderConfig]
    idempotency_key: str | None = None


class AutoRemixRequest(BaseModel):
    project_id: str
    source_track_id: str
    preferred_genre: str | None = None


class LearnReferenceRequest(BaseModel):
    project_id: str
    track_id: str
    profile_name: str = Field(min_length=1, max_length=120)


class ApplyReferenceRequest(BaseModel):
    project_id: str
    target_track_id: str
    reference_profile_id: str
    name: str = ""


class CompatibleMixRequest(BaseModel):
    bpm: float = Field(default=140.0, ge=50.0, le=220.0)
    musical_key: str = "Am"
    query: str = ""


class AnalysisOverrideRequest(BaseModel):
    bpm: float | None = Field(default=None, ge=40.0, le=240.0)
    musical_key: str | None = Field(default=None, max_length=24)
    beat_offset_seconds: float | None = Field(default=None, ge=-5.0, le=5.0)



