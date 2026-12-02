"""AI Remix Producer routes: Arrangement Generator, Multi-Version & Real Audio Rendering."""

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import (
    ArrangementSection,
    AudioAnalysis,
    Project,
    RemixTrack,
    RemixVersion,
    SourceTrack,
    Stem,
    UsageLog,
)
from app.schemas.schemas import RemixCreateRequest
from app.services.audio_engine import render_remix_audio
from app.services.storage import StorageService

router = APIRouter(prefix="/api/remix", tags=["AI Remix Producer"])

DEFAULT_ARRANGEMENT = [
    {"section_type": "Intro", "bars": 8, "energy": 0.45},
    {"section_type": "Build-up", "bars": 8, "energy": 0.72},
    {"section_type": "Drop 1", "bars": 16, "energy": 0.95},
    {"section_type": "Break", "bars": 8, "energy": 0.40},
    {"section_type": "Drop 2", "bars": 16, "energy": 1.00},
    {"section_type": "Outro", "bars": 8, "energy": 0.50},
]


def _serialize_remix(rv: RemixVersion, storage: StorageService) -> dict:
    return {
        "id": rv.id,
        "project_id": rv.project_id,
        "source_track_id": rv.source_track_id,
        "name": rv.name,
        "genre": rv.genre,
        "bpm": rv.bpm,
        "musical_key": rv.musical_key,
        "energy": rv.energy,
        "target_duration_seconds": rv.target_duration_seconds,
        "vocal_mode": rv.vocal_mode,
        "melody_mode": rv.melody_mode,
        "output_duration_seconds": rv.output_duration_seconds,
        "waveform_peaks": rv.waveform_peaks or [],
        "stream_url": storage.get_signed_url(rv.output_storage_key) if rv.output_storage_key else None,
        "sections": [
            {
                "id": s.id,
                "section_type": s.section_type,
                "bars": s.bars,
                "start_bar": s.start_bar,
                "energy": s.energy,
            }
            for s in sorted(rv.sections, key=lambda x: x.sort_order)
        ],
        "tracks": [
            {
                "id": t.id,
                "name": t.name,
                "role": t.role,
                "volume": t.volume,
                "pan": t.pan,
                "muted": t.muted,
                "solo": t.solo,
                "effects": t.effects,
                "clips": t.clips,
            }
            for t in rv.tracks
        ],
        "created_at": rv.created_at.isoformat() if rv.created_at else None,
    }


@router.get("/project/{project_id}")
def list_remixes(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    items = (
        db.query(RemixVersion)
        .filter(RemixVersion.project_id == project_id)
        .order_by(RemixVersion.created_at.desc())
        .all()
    )
    return {"items": [_serialize_remix(rv, storage) for rv in items]}


@router.post("/create", status_code=201)
def create_and_render_remix(
    body: RemixCreateRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    storage = StorageService()
    source_path = None
    vocal_stem_path = None
    source_bpm = None
    if body.source_track_id:
        src = db.query(SourceTrack).filter(SourceTrack.id == body.source_track_id).first()
        if src:
            source_path = storage.ensure_local_copy(src.storage_key)
            vocal_stem = (
                db.query(Stem)
                .filter(Stem.track_id == src.id, Stem.stem_type == "vocal", Stem.status == "completed")
                .order_by(Stem.created_at.desc())
                .first()
            )
            if vocal_stem:
                try:
                    vocal_stem_path = storage.ensure_local_copy(vocal_stem.storage_key)
                except FileNotFoundError:
                    vocal_stem_path = None
            analysis = (
                db.query(AudioAnalysis)
                .filter(AudioAnalysis.track_id == src.id)
                .order_by(AudioAnalysis.created_at.desc())
                .first()
            )
            if analysis:
                source_bpm = analysis.bpm

    sections_cfg = body.arrangement or DEFAULT_ARRANGEMENT
    remix_id = str(uuid.uuid4())
    out_key = f"projects/{body.project_id}/remixes/{remix_id}.wav"
    out_path = storage.local_path_for(out_key)

    render_meta = render_remix_audio(
        out_wav=out_path,
        source_path=source_path,
        source_bpm=source_bpm,
        genre=body.genre,
        target_bpm=body.bpm,
        musical_key=body.musical_key,
        energy=body.energy,
        duration_seconds=body.target_duration_seconds,
        vocal_mode=body.vocal_mode,
        melody_mode=body.melody_mode,
        sections=sections_cfg,
        vocal_stem_path=vocal_stem_path,
    )
    storage.save_file(out_key, out_path, "audio/wav")

    rv = RemixVersion(
        id=remix_id,
        project_id=body.project_id,
        source_track_id=body.source_track_id,
        name=body.name,
        genre=body.genre,
        bpm=body.bpm,
        musical_key=body.musical_key,
        energy=body.energy,
        target_duration_seconds=body.target_duration_seconds,
        vocal_mode=body.vocal_mode,
        melody_mode=body.melody_mode,
        output_storage_key=out_key,
        output_duration_seconds=render_meta["duration_seconds"],
        waveform_peaks=render_meta["waveform_peaks"],
        config={"arrangement": sections_cfg, "vocal_source_used": render_meta.get("vocal_source_used", "instrumental")},
    )
    db.add(rv)
    db.flush()

    cur_bar = 1
    for idx, sec in enumerate(sections_cfg):
        bars = int(sec.get("bars", 8))
        db.add(
            ArrangementSection(
                remix_version_id=rv.id,
                section_type=str(sec.get("section_type", "Drop 1")),
                bars=bars,
                start_bar=cur_bar,
                energy=float(sec.get("energy", body.energy)),
                sort_order=idx,
            )
        )
        cur_bar += bars

    default_tracks = [
        ("Vocal Track", "vocal", 0.9),
        ("Punch Kick & Drums", "drums", 0.95),
        ("Off-beat / Rolling Bass", "bass", 0.88),
        ("AI Lead Synth", "lead", 0.82),
        ("Risers & FX", "fx", 0.75),
    ]
    for t_name, role, vol in default_tracks:
        db.add(
            RemixTrack(
                remix_version_id=rv.id,
                name=t_name,
                role=role,
                volume=vol,
                muted=(role == "vocal" and body.vocal_mode == "instrumental"),
                effects={"eq_low": 0, "eq_mid": 0, "eq_high": 0, "reverb": 0.15, "sidechain": 0.6},
                clips=[
                    {
                        "id": str(uuid.uuid4()),
                        "start": 0.0,
                        "duration": render_meta["duration_seconds"],
                        "clip_start": 0.0,
                        "clip_end": render_meta["duration_seconds"],
                        "source_type": "remix_version",
                        "source_id": rv.id,
                        "label": t_name,
                    }
                ],
            )
        )

    db.add(UsageLog(action="remix.render", resource_type="audio_engine", meta={"remix_id": rv.id, "genre": body.genre}))
    db.commit()
    db.refresh(rv)
    return _serialize_remix(rv, storage)
