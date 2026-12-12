"""AI Music Generator routes (MIDI, Drum Pattern, Bassline, Melody, Chord, Arp, Full Beat)."""

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import SampleAsset
from app.schemas.schemas import GenerateMusicRequest
from app.services.audio_engine import generate_midi_and_audio, generate_punchy_bass_clip
from app.services.storage import StorageService

router = APIRouter(prefix="/api/generator", tags=["AI Music Generator"])


@router.get("/project/{project_id}")
def list_generated_assets(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    assets = (
        db.query(SampleAsset)
        .filter(SampleAsset.project_id == project_id)
        .order_by(SampleAsset.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": a.id,
                "name": a.name,
                "asset_type": a.asset_type,
                "genre": a.genre,
                "bpm": a.bpm,
                "musical_key": a.musical_key,
                "file_size_bytes": a.file_size_bytes,
                "midi_data": a.midi_data,
                "stream_url": storage.get_signed_url(a.storage_key),
                "midi_url": storage.get_signed_url(a.midi_data["midi_key"]) if isinstance(a.midi_data, dict) and a.midi_data.get("midi_key") else None,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in assets
        ]
    }


@router.post("/generate", status_code=201)
def generate_music(
    body: GenerateMusicRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    asset_id = str(uuid.uuid4())
    folder = f"generated/{body.project_id or 'global'}"
    wav_key = f"{folder}/{asset_id}.wav"
    mid_key = f"{folder}/{asset_id}.mid"

    wav_path = storage.local_path_for(wav_key)
    mid_path = storage.local_path_for(mid_key)

    res = generate_midi_and_audio(
        out_wav=wav_path,
        out_mid=mid_path,
        gen_type=body.gen_type,
        genre=body.genre,
        bpm=body.bpm,
        musical_key=body.musical_key,
        bars=body.bars,
        render_audio=body.render_audio,
        seed=body.seed,
        swing=body.swing,
        velocity=body.velocity,
        quantize=body.quantize,
        time_signature=body.time_signature,
        include_percussion=body.include_percussion,
    )

    if body.render_audio and wav_path.exists():
        storage.save_file(wav_key, wav_path, "audio/wav")
    storage.save_file(mid_key, mid_path, "audio/midi")

    primary_key = wav_key if body.render_audio else mid_key
    primary_size = res["audio_size_bytes"] if body.render_audio else res["midi_size_bytes"]

    asset = SampleAsset(
        id=asset_id,
        project_id=body.project_id,
        name=f"{body.name} ({body.genre.upper()} {int(body.bpm)} BPM)",
        asset_type=body.gen_type,
        genre=body.genre,
        bpm=body.bpm,
        musical_key=body.musical_key,
        storage_key=primary_key,
        midi_data={
            "events": res["events"],
            "midi_key": mid_key,
            "duration_seconds": res["duration_seconds"],
            "seed": res["seed_used"],
            "swing": res["swing"],
            "velocity": res["velocity"],
            "quantize": res["quantize"],
            "time_signature": res["time_signature"],
            "bars": body.bars,
            "genre": body.genre,
            "bpm": body.bpm,
            "musical_key": body.musical_key,
        },
        file_size_bytes=primary_size,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    return {
        "id": asset.id,
        "name": asset.name,
        "asset_type": asset.asset_type,
        "genre": asset.genre,
        "bpm": asset.bpm,
        "musical_key": asset.musical_key,
        "duration_seconds": res["duration_seconds"],
        "midi_notes": res["midi_notes"],
        "seed": res["seed_used"],
        "swing": res["swing"],
        "velocity": res["velocity"],
        "quantize": res["quantize"],
        "time_signature": res["time_signature"],
        "stream_url": storage.get_signed_url(primary_key),
        "midi_url": storage.get_signed_url(mid_key),
    }


class PunchyBassRequest(BaseModel):
    project_id: str
    name: str = "AI Heavy Bass"
    bpm: float = Field(default=140.0, ge=60.0, le=200.0)
    musical_key: str = "Am"
    bars: int = Field(default=4, ge=1, le=16)
    bass_style: str = "vinahouse_offbeat"  # vinahouse_offbeat | 808_sub | square_sub | rolling_bass
    drive: float = Field(default=2.4, ge=1.0, le=4.5)
    sub_level: float = Field(default=0.88, ge=0.2, le=1.0)
    seed: int = Field(default=2026, ge=0, le=2147483647)


@router.post("/punchy-bass", status_code=201)
def generate_punchy_bass(
    body: PunchyBassRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Generate tight, punchy, saturated heavy bass WAV + MIDI (808 Sub / Square Sub / Vinahouse / Rolling)."""
    storage = StorageService()
    asset_id = str(uuid.uuid4())
    wav_key = f"projects/{body.project_id}/generated/{asset_id}.wav"
    mid_key = f"projects/{body.project_id}/generated/{asset_id}.mid"
    wav_path = storage.local_path_for(wav_key)
    mid_path = storage.local_path_for(mid_key)

    res = generate_punchy_bass_clip(
        out_wav=wav_path,
        out_mid=mid_path,
        bpm=body.bpm,
        musical_key=body.musical_key,
        bars=body.bars,
        bass_style=body.bass_style,
        drive=body.drive,
        sub_level=body.sub_level,
        seed=body.seed,
    )
    storage.save_file(wav_key, wav_path, "audio/wav")
    storage.save_file(mid_key, mid_path, "audio/midi")

    asset = SampleAsset(
        id=asset_id,
        project_id=body.project_id,
        name=body.name or f"Heavy Bass ({body.bass_style})",
        asset_type="heavy_bass",
        genre=body.bass_style,
        bpm=body.bpm,
        musical_key=body.musical_key,
        storage_key=wav_key,
        midi_data={
            "events": res["events"],
            "midi_key": mid_key,
            "duration_seconds": res["duration_seconds"],
            "bass_style": body.bass_style,
            "drive": body.drive,
            "sub_level": body.sub_level,
        },
        file_size_bytes=res["audio_size_bytes"],
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    return {
        "id": asset.id,
        "name": asset.name,
        "asset_type": asset.asset_type,
        "bass_style": body.bass_style,
        "bpm": asset.bpm,
        "musical_key": asset.musical_key,
        "duration_seconds": res["duration_seconds"],
        "midi_notes": res["midi_notes"],
        "drive": body.drive,
        "sub_level": body.sub_level,
        "stream_url": storage.get_signed_url(wav_key),
        "midi_url": storage.get_signed_url(mid_key),
    }
