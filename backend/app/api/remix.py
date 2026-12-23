"""AI Remix Producer routes: Arrangement Generator, Multi-Version & Real Audio Rendering."""

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import (
    AppSetting,
    ArrangementSection,
    AudioAnalysis,
    BeatLibraryItem,
    Project,
    RemixTrack,
    RemixVersion,
    SourceTrack,
    Stem,
    UsageLog,
)
from app.schemas.schemas import (
    ApplyReferenceRequest,
    ArrangementUpdateRequest,
    AutoRemixRequest,
    LearnReferenceRequest,
    RemixCreateRequest,
)
from app.services.audio_engine import analyze_audio_file, render_remix_audio
from app.services.storage import StorageService

router = APIRouter(prefix="/api/remix", tags=["AI Remix Producer"])

DEFAULT_ARRANGEMENT = [
    {"section_type": "Intro", "bars": 8, "energy": 0.45},
    {"section_type": "Build-up", "bars": 8, "energy": 0.72},
    {"section_type": "Drop 1", "bars": 16, "energy": 0.95},
    {"section_type": "Breakdown", "bars": 8, "energy": 0.40},
    {"section_type": "Drop 2", "bars": 16, "energy": 1.00},
    {"section_type": "Outro", "bars": 8, "energy": 0.50},
]

ARRANGEMENT_TEMPLATES = {
    "vinahouse": [
        {"section_type": "Intro", "bars": 8, "energy": 0.50},
        {"section_type": "Build-up", "bars": 8, "energy": 0.78},
        {"section_type": "Drop", "bars": 16, "energy": 0.98},
        {"section_type": "Breakdown", "bars": 8, "energy": 0.42},
        {"section_type": "Main", "bars": 16, "energy": 1.00},
        {"section_type": "Outro", "bars": 8, "energy": 0.50},
    ],
    "vinahouse_dap": [
        {"section_type": "Intro", "bars": 8, "energy": 0.55},
        {"section_type": "Build-up", "bars": 8, "energy": 0.82},
        {"section_type": "Drop 1", "bars": 16, "energy": 1.00},
        {"section_type": "Breakdown", "bars": 8, "energy": 0.45},
        {"section_type": "Drop 2", "bars": 16, "energy": 1.00},
        {"section_type": "Outro", "bars": 8, "energy": 0.50},
    ],
    "haiyang_vinahouse": [
        {"section_type": "Intro", "bars": 8, "energy": 0.52},
        {"section_type": "Build-up", "bars": 8, "energy": 0.84},
        {"section_type": "Drop 1", "bars": 16, "energy": 0.98},
        {"section_type": "Breakdown", "bars": 8, "energy": 0.44},
        {"section_type": "Drop 2", "bars": 16, "energy": 1.00},
        {"section_type": "Outro", "bars": 8, "energy": 0.50},
    ],
    "viet_remix": [
        {"section_type": "Intro", "bars": 8, "energy": 0.45},
        {"section_type": "Breakdown", "bars": 8, "energy": 0.55},
        {"section_type": "Build-up", "bars": 8, "energy": 0.80},
        {"section_type": "Drop", "bars": 16, "energy": 0.95},
        {"section_type": "Outro", "bars": 8, "energy": 0.45},
    ],
    "edm": [
        {"section_type": "Intro", "bars": 16, "energy": 0.40},
        {"section_type": "Build-up", "bars": 8, "energy": 0.82},
        {"section_type": "Drop", "bars": 16, "energy": 1.00},
        {"section_type": "Breakdown", "bars": 16, "energy": 0.35},
        {"section_type": "Outro", "bars": 8, "energy": 0.45},
    ],
    "house": [
        {"section_type": "Intro", "bars": 16, "energy": 0.50},
        {"section_type": "Main", "bars": 16, "energy": 0.78},
        {"section_type": "Breakdown", "bars": 8, "energy": 0.45},
        {"section_type": "Drop", "bars": 16, "energy": 0.88},
        {"section_type": "Outro", "bars": 16, "energy": 0.45},
    ],
}


@router.get("/arrangement-templates")
def get_arrangement_templates(
    owner_email: Annotated[str, Depends(require_owner)],
):
    return {"templates": ARRANGEMENT_TEMPLATES}


@router.put("/{remix_id}/arrangement")
def update_remix_arrangement(
    remix_id: str,
    body: ArrangementUpdateRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    rv = db.query(RemixVersion).filter(RemixVersion.id == remix_id).first()
    if not rv:
        raise HTTPException(status_code=404, detail="Không tìm thấy bản Remix")
    if not body.sections:
        raise HTTPException(status_code=400, detail="Arrangement phải có ít nhất 1 section")

    clean_sections = [
        {
            "section_type": str(s.get("section_type", "Section"))[:32],
            "bars": max(1, min(64, int(s.get("bars", 8)))),
            "energy": max(0.05, min(1.0, float(s.get("energy", 0.75)))),
        }
        for s in body.sections
    ]

    storage = StorageService()
    target_rv = rv
    if body.create_new_version:
        target_rv = RemixVersion(
            project_id=rv.project_id,
            source_track_id=rv.source_track_id,
            name=body.new_version_name or f"{rv.name} (Arr Edit)",
            genre=rv.genre,
            bpm=rv.bpm,
            musical_key=rv.musical_key,
            energy=rv.energy,
            target_duration_seconds=rv.target_duration_seconds,
            output_duration_seconds=rv.output_duration_seconds,
            vocal_mode=rv.vocal_mode,
            melody_mode=rv.melody_mode,
            waveform_peaks=rv.waveform_peaks or [],
            config=dict(rv.config or {}),
            output_storage_key=rv.output_storage_key,
        )
        db.add(target_rv)
        db.flush()
    else:
        db.query(ArrangementSection).filter(ArrangementSection.remix_version_id == target_rv.id).delete()

    bar_cursor = 1
    for idx, sec in enumerate(clean_sections):
        db.add(
            ArrangementSection(
                remix_version_id=target_rv.id,
                sort_order=idx,
                section_type=sec["section_type"],
                start_bar=bar_cursor,
                bars=sec["bars"],
                energy=sec["energy"],
            )
        )
        bar_cursor += sec["bars"]

    db.commit()
    db.refresh(target_rv)
    return _serialize_remix(target_rv, storage)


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
        "musicxml_url": storage.get_signed_url(rv.config["musicxml_key"]) if isinstance(rv.config, dict) and rv.config.get("musicxml_key") else None,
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
    detected_chords = None
    if body.source_track_id:
        src = db.query(SourceTrack).filter(SourceTrack.id == body.source_track_id).first()
        if src:
            source_path = storage.ensure_local_copy(src.storage_key)
            vocal_stem = (
                db.query(Stem)
                .filter(Stem.track_id == src.id, Stem.stem_type.in_(["vocal", "vocals"]), Stem.status == "completed")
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
                detected_chords = analysis.chords

    sections_cfg = body.arrangement or ARRANGEMENT_TEMPLATES.get(body.genre, DEFAULT_ARRANGEMENT)
    remix_id = str(uuid.uuid4())
    out_key = f"projects/{body.project_id}/remixes/{remix_id}.wav"
    out_path = storage.local_path_for(out_key)
    xml_key = f"projects/{body.project_id}/remixes/{remix_id}.musicxml"
    xml_path = storage.local_path_for(xml_key)

    beat_wav_path = None
    beat_bpm = None
    beat_key = None
    req_beat_id = getattr(body, "beat_library_id", None)
    if req_beat_id == "auto":
        candidates = (
            db.query(BeatLibraryItem)
            .filter(BeatLibraryItem.category == "Full Beat", BeatLibraryItem.storage_key.isnot(None))
            .all()
        )
        if candidates:
            note_map = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}
            def _r(k: str) -> int:
                s = (k or "Am").strip()
                return note_map.get(s[:-1] if (s.endswith("m") and not s.endswith("dim")) else s, 9)
            def _score(bi: BeatLibraryItem) -> float:
                kd = min(abs(_r(bi.musical_key) - _r(body.musical_key)) % 12, 12 - (abs(_r(bi.musical_key) - _r(body.musical_key)) % 12))
                bd = min(abs(float(bi.bpm) - float(body.bpm)), abs(float(bi.bpm) * 2 - float(body.bpm)), abs(float(bi.bpm) - float(body.bpm) * 2))
                return 100.0 - kd * 9.0 - bd * 0.7
            best_item = max(candidates, key=_score)
            try:
                beat_wav_path = storage.ensure_local_copy(best_item.storage_key)
                beat_bpm = best_item.bpm
                beat_key = best_item.musical_key
            except FileNotFoundError:
                beat_wav_path = None
    elif req_beat_id:
        beat_item = db.query(BeatLibraryItem).filter(BeatLibraryItem.id == req_beat_id).first()
        if beat_item and beat_item.storage_key:
            try:
                beat_wav_path = storage.ensure_local_copy(beat_item.storage_key)
                beat_bpm = beat_item.bpm
                beat_key = beat_item.musical_key
            except FileNotFoundError:
                beat_wav_path = None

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
        out_musicxml=xml_path,
        title=body.name,
        detected_chords=detected_chords,
        beat_wav_path=beat_wav_path,
        beat_bpm=beat_bpm,
        beat_key=beat_key,
    )
    storage.save_file(out_key, out_path, "audio/wav")
    if xml_path.exists():
        storage.save_file(xml_key, xml_path, "application/vnd.recordare.musicxml+xml")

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
        config={
            "arrangement": sections_cfg,
            "vocal_source_used": render_meta.get("vocal_source_used", "instrumental"),
            "musicxml_key": xml_key if xml_path.exists() else None,
            "engine": "LMMS-DSP + MuseScore-Harmony",
        },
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


@router.post("/ai-compose", status_code=201)
def ai_autonomous_compose_remix(
    body: dict,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Autonomous AI Remix Composer (LMMS DSP + MuseScore Harmony), works with or without a source track."""
    project_id = str(body.get("project_id", ""))
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    genre = str(body.get("genre") or project.genre or "vinahouse")
    bpm = float(body.get("bpm") or project.target_bpm or 140.0)
    musical_key = str(body.get("musical_key") or project.target_key or "Am")
    source_track_id = body.get("source_track_id") or None
    dur = float(body.get("target_duration_seconds") or 24.0)

    req = RemixCreateRequest(
        project_id=project_id,
        source_track_id=source_track_id,
        name=str(body.get("name") or f"AI Auto-Compose {genre.upper()} ({int(bpm)} BPM)"),
        genre=genre,
        bpm=max(60.0, min(200.0, bpm)),
        musical_key=musical_key,
        energy=0.92,
        target_duration_seconds=max(8.0, min(120.0, dur)),
        vocal_mode="keep_vocal" if source_track_id else "instrumental",
        melody_mode="supersaw",
        arrangement=ARRANGEMENT_TEMPLATES.get(genre, DEFAULT_ARRANGEMENT),
    )
    return create_and_render_remix(req, owner_email, db)


@router.post("/auto-remix", status_code=201)
def auto_remix_single_track(
    body: AutoRemixRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """1-Click AI Auto-Remix: Analyze a single song and automatically produce a full DJ Remix."""
    project = db.query(Project).filter(Project.id == body.project_id).first()
    src = db.query(SourceTrack).filter(SourceTrack.id == body.source_track_id).first()
    if not project or not src:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án hoặc bài hát nguồn.")

    storage = StorageService()
    local_src = storage.ensure_local_copy(src.storage_key)

    # Analyze if not already analyzed
    analysis = (
        db.query(AudioAnalysis)
        .filter(AudioAnalysis.track_id == src.id)
        .order_by(AudioAnalysis.created_at.desc())
        .first()
    )
    if analysis:
        src_bpm = analysis.bpm
        src_key = analysis.musical_key
        src_energy = analysis.energy
    else:
        res = analyze_audio_file(local_src)
        src_bpm = res["bpm"]
        src_key = res["musical_key"]
        src_energy = res["energy"]

    # Infer best DJ genre & target BPM
    if body.preferred_genre:
        genre = body.preferred_genre
    elif src_bpm >= 135:
        genre = "vinahouse"
    elif src_bpm >= 127:
        genre = "viet_remix"
    elif src_energy >= 0.7:
        genre = "edm"
    else:
        genre = "house"

    target_bpm_map = {
        "vinahouse": 140.0,
        "viet_remix": 134.0,
        "edm": 128.0,
        "house": 124.0,
        "techno": 136.0,
        "trance": 138.0,
    }
    target_bpm = target_bpm_map.get(genre, max(124.0, min(145.0, src_bpm)))
    target_dur = min(48.0, max(16.0, src.duration_seconds or 32.0))

    req = RemixCreateRequest(
        project_id=body.project_id,
        source_track_id=src.id,
        name=f"AI Auto-Remix ({genre.upper()}) - {src.title}",
        genre=genre,
        bpm=target_bpm,
        musical_key=src_key,
        energy=min(0.95, max(0.75, src_energy + 0.15)),
        target_duration_seconds=target_dur,
        vocal_mode="keep_vocal",
        melody_mode="ai_lead",
    )
    return create_and_render_remix(req, owner_email, db)


def _get_saved_profiles(db: Session) -> list[dict]:
    row = db.query(AppSetting).filter(AppSetting.key == "reference_style_profiles").first()
    if not row or not isinstance(row.value, dict):
        return []
    return list(row.value.get("profiles") or [])


@router.get("/reference-profiles")
def list_reference_profiles(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    return {"items": _get_saved_profiles(db)}


@router.post("/learn-reference", status_code=201)
def learn_reference_remix_style(
    body: LearnReferenceRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Analyze a pre-remixed reference track to extract its Remix DNA (BPM, Key, Energy, Structure)."""
    track = db.query(SourceTrack).filter(SourceTrack.id == body.track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài remix mẫu.")

    storage = StorageService()
    local_file = storage.ensure_local_copy(track.storage_key)
    res = analyze_audio_file(local_file)

    raw_bpm = float(res.get("bpm") or 140.0)
    safe_bpm = max(60.0, min(200.0, raw_bpm if raw_bpm > 0 else 140.0))
    raw_key = str(res.get("musical_key") or "Am")
    safe_key = "Am" if raw_key.lower() == "unknown" else raw_key[:16]
    inferred_genre = "vinahouse" if safe_bpm >= 136 else ("viet_remix" if safe_bpm >= 130 else "edm")
    arrangement = []
    for seg in res.get("segments") or []:
        dur_s = max(4.0, float(seg.get("end_time", 8.0)) - float(seg.get("start_time", 0.0)))
        bars = max(4, min(16, int(round(dur_s * safe_bpm / 240.0 / 4.0) * 4) or 8))
        sec_type = "Drop 1" if seg.get("label") in ("Drop", "Chorus") else ("Build-up" if seg.get("label") == "Pre-Chorus" else str(seg.get("label", "Main")))
        arrangement.append({"section_type": sec_type, "bars": bars, "energy": float(seg.get("energy_level", 0.75))})

    profile = {
        "id": str(uuid.uuid4()),
        "name": (body.profile_name or "").strip() or f"Style: {track.title}",
        "source_track_title": track.title,
        "genre": inferred_genre,
        "bpm": round(safe_bpm, 1),
        "musical_key": safe_key,
        "energy": float(res.get("energy") or 0.8),
        "mood": str(res.get("mood") or "Energetic"),
        "loudness_lufs": float(res.get("loudness_lufs") or -10.0),
        "arrangement": arrangement or DEFAULT_ARRANGEMENT,
    }

    profiles = _get_saved_profiles(db)
    profiles.insert(0, profile)
    row = db.query(AppSetting).filter(AppSetting.key == "reference_style_profiles").first()
    if row:
        row.value = {"profiles": profiles[:20]}
    else:
        db.add(AppSetting(key="reference_style_profiles", value={"profiles": profiles[:20]}))
    db.commit()
    return profile


@router.post("/apply-reference", status_code=201)
def apply_reference_remix_style(
    body: ApplyReferenceRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Apply a learned Reference Remix DNA Profile to a new target song."""
    profiles = _get_saved_profiles(db)
    profile = next((p for p in profiles if p["id"] == body.reference_profile_id), None)
    if not profile:
        raise HTTPException(status_code=404, detail="Không tìm thấy Style Reference đã học.")

    target = db.query(SourceTrack).filter(SourceTrack.id == body.target_track_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài hát mới để phối.")

    req = RemixCreateRequest(
        project_id=body.project_id,
        source_track_id=target.id,
        name=body.name.strip() or f"{target.title} (Style: {profile['name']})",
        genre=profile["genre"],
        bpm=float(profile["bpm"]),
        musical_key=profile["musical_key"],
        energy=float(profile["energy"]),
        target_duration_seconds=min(48.0, max(16.0, target.duration_seconds or 32.0)),
        vocal_mode="keep_vocal",
        melody_mode="ai_lead",
        arrangement=profile.get("arrangement") or DEFAULT_ARRANGEMENT,
    )
    return create_and_render_remix(req, owner_email, db)


from pydantic import BaseModel as _AutoBaseModel, Field as _AutoField


class AutoBySongNameRequest(_AutoBaseModel):
    project_id: str
    song_name: str = _AutoField(..., min_length=2, max_length=200)
    target_duration_seconds: float = _AutoField(default=60.0, ge=16.0, le=120.0)
    use_modal_demucs: bool = True


def _pick_best_library_beat(db: Session, target_key: str, target_bpm: float) -> tuple[BeatLibraryItem | None, float]:
    candidates = (
        db.query(BeatLibraryItem)
        .filter(BeatLibraryItem.category == "Full Beat", BeatLibraryItem.storage_key.isnot(None))
        .all()
    )
    if not candidates:
        return None, 0.0
    note_map = {
        "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
        "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
    }
    def _root(k: str) -> int:
        s = (k or "Am").strip()
        return note_map.get(s[:-1] if (s.endswith("m") and not s.endswith("dim")) else s, 9)
    best_item = None
    best_score = -1.0
    for bi in candidates:
        kd = abs(_root(bi.musical_key) - _root(target_key)) % 12
        kd = min(kd, 12 - kd)
        bd = min(
            abs(float(bi.bpm) - float(target_bpm)),
            abs(float(bi.bpm) * 2.0 - float(target_bpm)),
            abs(float(bi.bpm) - float(target_bpm) * 2.0),
        )
        pure_bonus = 6.0 if "Pure Drums" in (bi.name or "") else 0.0
        sc = max(0.0, 100.0 - kd * 9.0 - bd * 0.7 + pure_bonus)
        if sc > best_score:
            best_score = sc
            best_item = bi
    return best_item, round(min(100.0, best_score), 1)


@router.post("/auto-by-song-name", status_code=201)
async def auto_remix_by_song_name(
    body: AutoBySongNameRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """1-click end-to-end: search song by name -> analyze BPM/Key -> separate clean vocal -> pick best beat -> render remix."""
    import base64
    import subprocess
    from pathlib import Path

    import soundfile as sf
    import yt_dlp

    from app.services.cloud_ai import CloudStemAdapter

    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    q = body.song_name.strip()
    skip_words = ("remix", "nonstop", "vinahouse", "speed up", "mashup", "karaoke", "beat")
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True, "skip_download": True}) as ydl:
            info = ydl.extract_info(f"ytsearch5:{q} official audio", download=False)
            entries = (info or {}).get("entries") or []
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Không tìm được bài hát: {exc}") from exc

    if not entries:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy bài hát phù hợp cho '{q}'.")

    chosen = next(
        (e for e in entries if not any(w in (e.get("title") or "").lower() for w in skip_words)),
        entries[0],
    )
    video_url = chosen.get("webpage_url") or chosen.get("url") or f"https://www.youtube.com/watch?v={chosen.get('id')}"
    track_title = str(chosen.get("title") or q)[:200]

    storage = StorageService()
    track_id = str(uuid.uuid4())
    src_key = f"projects/{project.id}/sources/{track_id}.mp3"
    local_mp3 = storage.local_path_for(src_key)
    local_mp3.parent.mkdir(parents=True, exist_ok=True)
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(local_mp3)[:-4] + ".%(ext)s",
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
        "quiet": True,
        "no_warnings": True,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.extract_info(video_url, download=True)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Không tải được audio từ YouTube: {exc}") from exc

    sf_info = sf.info(str(local_mp3))
    storage.save_file(src_key, local_mp3, "audio/mpeg")
    meta = analyze_audio_file(local_mp3)

    src = SourceTrack(
        id=track_id,
        project_id=project.id,
        title=track_title,
        original_filename=f"{track_id}.mp3",
        format="mp3",
        storage_key=src_key,
        storage_provider=storage.provider_name,
        file_size_bytes=local_mp3.stat().st_size,
        duration_seconds=float(sf_info.duration),
        sample_rate=int(sf_info.samplerate),
        channels=int(sf_info.channels),
        waveform_peaks=meta.get("analysis_meta", {}).get("waveform_peaks", []),
        source_url=video_url,
    )
    db.add(src)
    db.flush()
    analysis = AudioAnalysis(
        track_id=src.id,
        bpm=float(meta["bpm"]),
        musical_key=str(meta["musical_key"]),
        scale=str(meta.get("scale", "minor")),
        energy=float(meta.get("energy", 0.65)),
        mood=str(meta.get("mood", "Energetic")),
        vocal_presence=float(meta.get("vocal_presence", 0.7)),
        tempo_stability=float(meta.get("tempo_stability", 0.95)),
        chords=meta.get("chords", []),
        loudness_lufs=float(meta.get("loudness_lufs", -14.0)),
        peak_db=float(meta.get("peak_db", -1.0)),
        bpm_confidence=float(meta.get("bpm_confidence", 0.9)),
        key_confidence=float(meta.get("key_confidence", 0.7)),
        analysis_meta=meta.get("analysis_meta", {}),
    )
    db.add(analysis)
    db.commit()

    clip_start = 20.0 if float(sf_info.duration) > 95.0 else 0.0
    clip_dur = min(65.0, max(16.0, float(sf_info.duration) - clip_start))
    clip_path = Path(str(local_mp3)[:-4] + "_hook.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-ss", str(clip_start), "-t", str(clip_dur), "-i", str(local_mp3), "-b:a", "192k", str(clip_path)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    vocal_stem_path = None
    if body.use_modal_demucs:
        adapter = CloudStemAdapter()
        if adapter.is_configured():
            stem_res = await adapter.separate_stems(clip_path, track_id)
            if stem_res.get("ok"):
                stems_map = (stem_res.get("data") or {}).get("stems") or {}
                for stem_type, b64_data in stems_map.items():
                    if stem_type not in {"vocals", "drums", "bass", "other"} or not isinstance(b64_data, str):
                        continue
                    raw_bytes = base64.b64decode(b64_data)
                    s_key = f"projects/{project.id}/stems/{track_id}/{stem_type}.wav"
                    storage.save_bytes(s_key, raw_bytes, content_type="audio/wav")
                    db.add(
                        Stem(
                            track_id=track_id,
                            stem_type=stem_type,
                            storage_key=s_key,
                            file_size_bytes=len(raw_bytes),
                            duration_seconds=clip_dur,
                            provider="cloud_demucs",
                            status="completed",
                        )
                    )
                    if stem_type == "vocals":
                        vocal_stem_path = storage.ensure_local_copy(s_key)
                db.commit()

    target_bpm = 136.0
    beat_item, match_score = _pick_best_library_beat(db, analysis.musical_key, target_bpm)
    beat_wav_path = None
    beat_bpm = None
    beat_key = None
    if beat_item and beat_item.storage_key:
        try:
            beat_wav_path = storage.ensure_local_copy(beat_item.storage_key)
            beat_bpm = beat_item.bpm
            beat_key = beat_item.musical_key
        except FileNotFoundError:
            beat_wav_path = None

    remix_id = str(uuid.uuid4())
    out_key = f"projects/{project.id}/remixes/{remix_id}.wav"
    out_path = storage.local_path_for(out_key)
    arr = [
        {"section_type": "Intro", "bars": 4, "energy": 0.65},
        {"section_type": "Drop 1", "bars": 16, "energy": 0.98},
        {"section_type": "Drop 2", "bars": 16, "energy": 1.00},
    ]
    render_meta = render_remix_audio(
        out_wav=out_path,
        source_path=clip_path,
        source_bpm=analysis.bpm,
        genre=beat_item.genre if beat_item else "vinahouse_dap",
        target_bpm=target_bpm,
        musical_key=analysis.musical_key,
        energy=0.96,
        duration_seconds=min(body.target_duration_seconds, clip_dur),
        vocal_mode="keep_vocal",
        melody_mode="original",
        sections=arr,
        vocal_stem_path=vocal_stem_path,
        title=f"{track_title} - AI Auto Remix",
        source_offset_seconds=0.0,
        detected_chords=analysis.chords,
        beat_wav_path=beat_wav_path,
        beat_bpm=beat_bpm,
        beat_key=beat_key,
    )
    storage.save_file(out_key, out_path, "audio/wav")

    rv = RemixVersion(
        id=remix_id,
        project_id=project.id,
        source_track_id=src.id,
        name=f"{track_title[:48]} • AI Auto Beat Match",
        genre=beat_item.genre if beat_item else "vinahouse_dap",
        bpm=target_bpm,
        musical_key=analysis.musical_key,
        energy=0.96,
        target_duration_seconds=min(body.target_duration_seconds, clip_dur),
        vocal_mode="keep_vocal",
        melody_mode="original",
        output_storage_key=out_key,
        output_duration_seconds=render_meta["duration_seconds"],
        waveform_peaks=render_meta["waveform_peaks"],
        config={
            "arrangement": arr,
            "vocal_source_used": render_meta.get("vocal_source_used"),
            "beat_library_id": beat_item.id if beat_item else None,
            "matched_beat_name": beat_item.name if beat_item else "TR-909 Built-in Samples",
            "match_score": match_score,
        },
    )
    db.add(rv)
    db.commit()
    return {
        "id": rv.id,
        "name": rv.name,
        "source_track_title": track_title,
        "source_bpm": analysis.bpm,
        "source_key": analysis.musical_key,
        "target_bpm": target_bpm,
        "matched_beat_name": beat_item.name if beat_item else "TR-909 Built-in Samples",
        "match_score": match_score,
        "vocal_source_used": render_meta.get("vocal_source_used"),
        "duration_seconds": rv.output_duration_seconds,
        "stream_url": storage.get_signed_url(out_key),
    }
