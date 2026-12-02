"""AI Music Analysis & Song Structure Detection routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AudioAnalysis, BeatMap, SongStructureSegment, SourceTrack
from app.schemas.schemas import SegmentUpdate
from app.services.audio_engine import analyze_audio_file
from app.services.storage import StorageService

router = APIRouter(prefix="/api/analysis", tags=["Analysis"])


def _serialize_analysis(a: AudioAnalysis) -> dict:
    bm = a.beat_maps[0] if a.beat_maps else None
    return {
        "id": a.id,
        "track_id": a.track_id,
        "bpm": a.bpm,
        "musical_key": a.musical_key,
        "scale": a.scale,
        "energy": a.energy,
        "mood": a.mood,
        "vocal_presence": a.vocal_presence,
        "tempo_stability": a.tempo_stability,
        "chords": a.chords or [],
        "loudness_lufs": a.loudness_lufs,
        "peak_db": a.peak_db,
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


@router.post("/analyze/{track_id}")
def run_analysis(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")

    storage = StorageService()
    local_file = storage.ensure_local_copy(track.storage_key)
    res = analyze_audio_file(local_file)

    # Remove previous analysis for clean state
    db.query(AudioAnalysis).filter(AudioAnalysis.track_id == track_id).delete()
    db.flush()

    analysis = AudioAnalysis(
        track_id=track_id,
        bpm=res["bpm"],
        musical_key=res["musical_key"],
        scale=res["scale"],
        energy=res["energy"],
        mood=res["mood"],
        vocal_presence=res["vocal_presence"],
        tempo_stability=res["tempo_stability"],
        chords=res["chords"],
        loudness_lufs=res["loudness_lufs"],
        peak_db=res["peak_db"],
    )
    db.add(analysis)
    db.flush()

    bm = BeatMap(
        analysis_id=analysis.id,
        beats=res["beat_map"]["beats"],
        downbeats=res["beat_map"]["downbeats"],
        bars=res["beat_map"]["bars"],
        phrases=res["beat_map"]["phrases"],
    )
    db.add(bm)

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
    return _serialize_analysis(analysis)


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
