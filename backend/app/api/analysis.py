"""AI Music Analysis, Manual Overrides, Multi-Zoom Waveform & Worker Job Integration."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AudioAnalysis, BeatLibraryItem, BeatMap, SongStructureSegment, SourceTrack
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


def _key_semitone_info(src_key: str, tgt_key: str) -> tuple[int, int]:
    """Return (abs_distance_0_to_6, signed_shift_-5_to_6) between two key roots."""
    note_map = {
        "C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5,
        "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11,
    }
    def _root(k: str) -> int:
        s = (k or "Am").strip()
        if s.endswith("m") and not s.endswith("dim"):
            s = s[:-1]
        return note_map.get(s, 9)
    signed = (_root(tgt_key) - _root(src_key)) % 12
    if signed > 6:
        signed -= 12
    return abs(signed), signed


def _smart_bpm_diff(bpm_a: float, bpm_b: float) -> float:
    """Compare BPMs including half-time / double-time compatibility."""
    a, b = float(bpm_a or 0), float(bpm_b or 0)
    if a <= 0 or b <= 0:
        return 999.0
    return min(abs(a - b), abs(a * 2.0 - b), abs(a - b * 2.0))


@router.get("/{track_id}/recommendations")
def get_mix_recommendations(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = 5,
):
    """Auto-recommend matching saved Beats & compatible Songs to mix/mashup with a track."""
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    analysis = (
        db.query(AudioAnalysis)
        .filter(AudioAnalysis.track_id == track_id)
        .order_by(AudioAnalysis.created_at.desc())
        .first()
    )
    if not analysis:
        return {"needs_analysis": True, "track_id": track_id, "matched_beats": [], "matched_tracks": []}

    storage = StorageService()
    src_bpm = float(analysis.bpm)
    src_key = str(analysis.musical_key)

    # 1. Rank saved Full Beat items from Beat Library
    beats = (
        db.query(BeatLibraryItem)
        .filter(BeatLibraryItem.category == "Full Beat", BeatLibraryItem.storage_key.isnot(None))
        .all()
    )
    scored_beats = []
    for b in beats:
        k_dist, shift = _key_semitone_info(b.musical_key, src_key)
        b_diff = _smart_bpm_diff(b.bpm, src_bpm)
        score = round(max(0.0, 100.0 - k_dist * 9.0 - b_diff * 0.7), 1)
        scored_beats.append((score, k_dist, shift, b_diff, b))
    scored_beats.sort(key=lambda x: x[0], reverse=True)

    # 2. Rank other analyzed SourceTracks for DJ mixing / mashup
    other_tracks = db.query(SourceTrack).filter(SourceTrack.id != track_id).all()
    scored_tracks = []
    for ot in other_tracks:
        oa = (
            db.query(AudioAnalysis)
            .filter(AudioAnalysis.track_id == ot.id)
            .order_by(AudioAnalysis.created_at.desc())
            .first()
        )
        if not oa:
            continue
        k_dist, shift = _key_semitone_info(oa.musical_key, src_key)
        b_diff = _smart_bpm_diff(oa.bpm, src_bpm)
        score = round(max(0.0, 100.0 - k_dist * 9.0 - b_diff * 0.7), 1)
        scored_tracks.append((score, k_dist, shift, b_diff, ot, oa))
    scored_tracks.sort(key=lambda x: x[0], reverse=True)

    return {
        "needs_analysis": False,
        "track_id": track_id,
        "source_bpm": src_bpm,
        "source_key": src_key,
        "matched_beats": [
            {
                "id": b.id,
                "name": b.name,
                "genre": b.genre,
                "bpm": b.bpm,
                "musical_key": b.musical_key,
                "duration_seconds": b.duration_seconds,
                "key_distance": k_dist,
                "pitch_shift_semitones": shift,
                "bpm_diff": round(b_diff, 1),
                "match_score": score,
                "stream_url": storage.get_signed_url(b.storage_key) if b.storage_key else None,
            }
            for score, k_dist, shift, b_diff, b in scored_beats[:limit]
        ],
        "matched_tracks": [
            {
                "id": ot.id,
                "project_id": ot.project_id,
                "title": ot.title,
                "bpm": oa.bpm,
                "musical_key": oa.musical_key,
                "key_distance": k_dist,
                "pitch_shift_semitones": shift,
                "bpm_diff": round(b_diff, 1),
                "match_score": score,
            }
            for score, k_dist, shift, b_diff, ot, oa in scored_tracks[:limit]
        ],
    }


@router.get("/{track_id}/external-suggestions")
def get_external_mix_suggestions(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Use backend-only Gemini API to suggest real external Vietnamese/international songs compatible for DJ mixing/mashup."""
    import json
    import httpx
    from app.core.config import get_settings

    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    analysis = (
        db.query(AudioAnalysis)
        .filter(AudioAnalysis.track_id == track_id)
        .order_by(AudioAnalysis.created_at.desc())
        .first()
    )
    if not analysis:
        return {"needs_analysis": True, "provider": "none", "suggestions": []}

    settings = get_settings()
    if not settings.gemini_api_key:
        return {
            "needs_analysis": False,
            "provider": "not_configured",
            "message": "Chưa cấu hình GEMINI_API_KEY trên backend.",
            "suggestions": [],
        }

    prompt = (
        f"Bạn là DJ/Music Producer chuyên nghiệp tại Việt Nam. "
        f"Bài hát hiện tại: \"{track.title}\", BPM={analysis.bpm}, Key={analysis.musical_key}, Mood={analysis.mood}, Energy={analysis.energy}. "
        f"Hãy gợi ý đúng 5 bài hát BÊN NGOÀI (ưu tiên 3 bài nhạc Việt V-Pop/Ballad/Remix nổi tiếng + 2 bài quốc tế/EDM) "
        f"có thể mix/mashup mượt mà cùng bài này (tương đồng Key/Camelot hoặc BPM/half-time/double-time). "
        f"Trả về DUY NHẤT JSON array hợp lệ (không markdown, không giải thích ngoài JSON), mỗi phần tử có các trường: "
        f"title (string), artist (string), bpm (number), musical_key (string), style (string), reason (string tiếng Việt ngắn gọn)."
    )
    headers = {"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"}
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }

    last_err = ""
    for model_name in ("gemini-2.5-flash", "gemini-3.8-flash"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, headers=headers, json=body)
            if resp.status_code != 200:
                last_err = f"HTTP {resp.status_code}"
                continue
            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            if text.startswith("```"):
                text = text.strip("`").replace("json", "", 1).strip()
            parsed = json.loads(text)
            if isinstance(parsed, list):
                cleaned = [
                    {
                        "title": str(item.get("title", ""))[:120],
                        "artist": str(item.get("artist", ""))[:100],
                        "bpm": item.get("bpm"),
                        "musical_key": str(item.get("musical_key", ""))[:16],
                        "style": str(item.get("style", ""))[:60],
                        "reason": str(item.get("reason", ""))[:260],
                    }
                    for item in parsed[:6]
                    if isinstance(item, dict) and item.get("title")
                ]
                return {
                    "needs_analysis": False,
                    "provider": model_name,
                    "source_bpm": analysis.bpm,
                    "source_key": analysis.musical_key,
                    "suggestions": cleaned,
                }
        except Exception as exc:
            last_err = str(exc)[:120]
            continue

    return {
        "needs_analysis": False,
        "provider": "unavailable",
        "message": f"Không thể lấy gợi ý từ Gemini lúc này ({last_err}).",
        "suggestions": [],
    }
