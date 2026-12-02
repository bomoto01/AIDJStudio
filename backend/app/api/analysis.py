"""AI Music Analysis, Manual Overrides, Multi-Zoom Waveform & Worker Job Integration."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AudioAnalysis, BeatMap, SongStructureSegment, SourceTrack
from app.schemas.schemas import AnalysisOverrideRequest, SegmentUpdate
from app.services.audio_engine import analyze_audio_file, extract_zoomed_waveform
from app.services.job_runner import create_job
from app.services.storage import StorageService

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


def _serialize_analysis(a: AudioAnalysis) -> dict:
    bm = a.beat_maps[0] if a.beat_maps else None
    return {
        "id": a.id,
        "track_id": a.track_id,
        "bpm": a.bpm,
        "bpm_confidence": a.bpm_confidence,
        "musical_key": a.musical_key,
        "key_confidence": a.key_confidence,
        "scale": a.scale,
        "beat_offset_seconds": a.beat_offset_seconds,
        "is_bpm_manual": a.is_bpm_manual,
        "is_key_manual": a.is_key_manual,
        "energy": a.energy,
        "mood": a.mood,
        "vocal_presence": a.vocal_presence,
        "tempo_stability": a.tempo_stability,
        "chords": a.chords or [],
        "loudness_lufs": a.loudness_lufs,
        "peak_db": a.peak_db,
        "analysis_meta": a.analysis_meta or {},
        "beat_map": {
            "beats": bm.beats if bm else [],
            "downbeats": bm.downbeats if bm else [],
            "bars": bm.bars if bm else [],
            "phrases": bm.phrases if bm else [],
        },
        "segments": [
            {
                "id": s.id,
                "label": s.label,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "energy_level": s.energy_level,
                "confidence": s.confidence,
                "sort_order": s.sort_order,
            }
            for s in sorted(a.segments, key=lambda x: x.sort_order)
        ],
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


def save_analysis_result(db: Session, track_id: str, res: dict) -> AudioAnalysis:
    """Persist full MIR analysis, BeatMap, and SongStructureSegments without losing track link."""
    db.query(AudioAnalysis).filter(AudioAnalysis.track_id == track_id).delete()
    db.flush()

    analysis = AudioAnalysis(
        track_id=track_id,
        bpm=res["bpm"],
        bpm_confidence=res.get("bpm_confidence", 0.0),
        musical_key=res["musical_key"],
        key_confidence=res.get("key_confidence", 0.0),
        scale=res["scale"],
        energy=res["energy"],
        mood=res["mood"],
        vocal_presence=res["vocal_presence"],
        tempo_stability=res["tempo_stability"],
        chords=res["chords"],
        loudness_lufs=res["loudness_lufs"],
        peak_db=res["peak_db"],
        analysis_meta=res.get("analysis_meta", {}),
    )
    db.add(analysis)
    db.flush()

    db.add(
        BeatMap(
            analysis_id=analysis.id,
            beats=res["beat_map"]["beats"],
            downbeats=res["beat_map"]["downbeats"],
            bars=res["beat_map"]["bars"],
            phrases=res["beat_map"]["phrases"],
        )
    )

    for seg in res["segments"]:
        db.add(
            SongStructureSegment(
                analysis_id=analysis.id,
                label=seg["label"],
                start_time=seg["start_time"],
                end_time=seg["end_time"],
                energy_level=seg["energy_level"],
                confidence=seg["confidence"],
                sort_order=seg["sort_order"],
            )
        )

    db.commit()
    db.refresh(analysis)
    return analysis


@router.post("/analyze/{track_id}")
def run_analysis(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    force: bool = Query(default=False),
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")

    if not force:
        existing = (
            db.query(AudioAnalysis)
            .filter(AudioAnalysis.track_id == track_id)
            .order_by(AudioAnalysis.created_at.desc())
            .first()
        )
        if existing:
            return _serialize_analysis(existing)

    storage = StorageService()
    local_file = storage.ensure_local_copy(track.storage_key)
    res = analyze_audio_file(local_file)
    analysis = save_analysis_result(db, track_id, res)
    return _serialize_analysis(analysis)


@router.post("/{track_id}/async", status_code=202)
def enqueue_analysis_job(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    force: bool = Query(default=False),
):
    """Queue audio analysis in PostgreSQL for execution by Standalone Worker."""
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    job = create_job(
        db=db,
        job_type="audio_analysis",
        project_id=track.project_id,
        payload={"track_id": track_id, "force": force},
    )
    return {"job_id": job.id, "status": job.status}


@router.get("/{track_id}")
def get_analysis(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    analysis = (
        db.query(AudioAnalysis)
        .filter(AudioAnalysis.track_id == track_id)
        .order_by(AudioAnalysis.created_at.desc())
        .first()
    )
    if not analysis:
        return {"analysis": None}
    return {"analysis": _serialize_analysis(analysis)}


@router.patch("/{track_id}")
def override_analysis_metadata(
    track_id: str,
    body: AnalysisOverrideRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Manually adjust BPM, Key, or Beat Offset without overwriting original auto-detected metadata."""
    analysis = (
        db.query(AudioAnalysis)
        .filter(AudioAnalysis.track_id == track_id)
        .order_by(AudioAnalysis.created_at.desc())
        .first()
    )
    if not analysis:
        raise HTTPException(status_code=404, detail="Chưa có kết quả phân tích để chỉnh sửa.")

    if body.bpm is not None:
        analysis.bpm = body.bpm
        analysis.is_bpm_manual = True
    if body.musical_key is not None:
        analysis.musical_key = body.musical_key
        analysis.is_key_manual = True
    if body.beat_offset_seconds is not None:
        analysis.beat_offset_seconds = body.beat_offset_seconds

    db.commit()
    db.refresh(analysis)
    return _serialize_analysis(analysis)


@router.get("/{track_id}/waveform")
def get_track_waveform(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    zoom: int = Query(default=1, ge=1, le=6),
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")

    if zoom == 1 and track.waveform_peaks:
        peaks = track.waveform_peaks
    else:
        storage = StorageService()
        local_file = storage.ensure_local_copy(track.storage_key)
        peaks = extract_zoomed_waveform(local_file, zoom=zoom)

    return {
        "track_id": track.id,
        "zoom": zoom,
        "duration_seconds": track.duration_seconds,
        "peaks": peaks,
    }


@router.put("/{analysis_id}/segments")
def update_structure_segments(
    analysis_id: str,
    segments: list[SegmentUpdate],
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    analysis = db.query(AudioAnalysis).filter(AudioAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Không tìm thấy kết quả phân tích.")

    meta = dict(analysis.analysis_meta or {})
    meta["structure_source"] = "user_edited"
    analysis.analysis_meta = meta

    db.query(SongStructureSegment).filter(SongStructureSegment.analysis_id == analysis_id).delete()
    for idx, seg in enumerate(segments):
        db.add(
            SongStructureSegment(
                analysis_id=analysis_id,
                label=seg.label,
                start_time=seg.start_time,
                end_time=seg.end_time,
                energy_level=seg.energy_level,
                confidence=1.0,
                sort_order=idx,
            )
        )
    db.commit()
    db.refresh(analysis)
    return _serialize_analysis(analysis)
