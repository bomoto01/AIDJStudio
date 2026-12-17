"""Cloud Stem Separation routes (Vocal, Drums, Bass, Other)."""

import base64
from typing import Annotated

import librosa
import soundfile as sf
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import SourceTrack, Stem
from app.services.cloud_ai import CloudStemAdapter
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(prefix="/api/stems", tags=["Stems"])


@router.get("/status")
def stem_adapter_status(owner_email: Annotated[str, Depends(require_owner)]):
    return CloudStemAdapter().status_report()


@router.get("/track/{track_id}")
def list_track_stems(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    stems = db.query(Stem).filter(Stem.track_id == track_id).all()
    adapter_status = CloudStemAdapter().status_report()
    return {
        "adapter": adapter_status,
        "items": [
            {
                "id": s.id,
                "track_id": s.track_id,
                "stem_type": s.stem_type,
                "file_size_bytes": s.file_size_bytes,
                "duration_seconds": s.duration_seconds,
                "provider": s.provider,
                "status": s.status,
                "stream_url": storage.get_signed_url(s.storage_key),
            }
            for s in stems
        ],
    }


@router.post("/separate/{track_id}")
async def separate_track_stems(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    model: str = "htdemucs",
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")

    safe_model = model if model in {"htdemucs", "htdemucs_6s"} else "htdemucs"
    adapter = CloudStemAdapter()
    if not adapter.is_configured():
        return {
            "status": "PENDING_CONFIGURATION",
            "adapter": adapter.status_report(),
            "items": [],
        }

    storage = StorageService()
    local_file = storage.ensure_local_copy(track.storage_key)
    result = (
        await adapter.separate_stems(local_file, track_id)
        if safe_model == "htdemucs"
        else await adapter.separate_stems(local_file, track_id, model=safe_model)
    )
    if not result.get("ok"):
        return {
            "status": "PENDING_CONFIGURATION",
            "message": result.get("message"),
            "adapter": adapter.status_report(),
            "items": [],
        }

    stems_map = (result.get("data") or {}).get("stems") or {}
    db.query(Stem).filter(Stem.track_id == track_id).delete()
    saved_items = []
    for stem_type, b64_data in stems_map.items():
        if stem_type not in {"vocals", "drums", "bass", "guitar", "piano", "other"} or not isinstance(b64_data, str):
            continue
        raw_bytes = base64.b64decode(b64_data)
        s_key = f"projects/{track.project_id}/stems/{track_id}/{stem_type}.wav"
        res_id = quota_guard.reserve(len(raw_bytes))
        try:
            storage.save_bytes(s_key, raw_bytes, content_type="audio/wav")
        finally:
            quota_guard.release(res_id)

        stem_row = Stem(
            track_id=track_id,
            stem_type=stem_type,
            storage_key=s_key,
            file_size_bytes=len(raw_bytes),
            duration_seconds=track.duration_seconds,
            provider="cloud_demucs",
            status="completed",
        )
        db.add(stem_row)
        db.flush()
        saved_items.append({
            "id": stem_row.id,
            "track_id": stem_row.track_id,
            "stem_type": stem_row.stem_type,
            "file_size_bytes": stem_row.file_size_bytes,
            "duration_seconds": stem_row.duration_seconds,
            "provider": stem_row.provider,
            "status": stem_row.status,
            "stream_url": storage.get_signed_url(s_key),
        })

    db.commit()
    return {"status": "COMPLETED", "model": safe_model, "adapter": adapter.status_report(), "items": saved_items}


class StemTransformRequest(BaseModel):
    semitones: float = Field(default=0.0, ge=-12.0, le=12.0)
    tempo_rate: float = Field(default=1.0, ge=0.5, le=2.0)


@router.post("/{stem_id}/transform")
def transform_stem_pitch_tempo(
    stem_id: str,
    body: StemTransformRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """StemDeck-style pitch (semitones) & tempo shifting for any separated stem."""
    stem = db.query(Stem).filter(Stem.id == stem_id).first()
    if not stem:
        raise HTTPException(status_code=404, detail="Không tìm thấy stem.")

    storage = StorageService()
    local_in = storage.ensure_local_copy(stem.storage_key)
    y, sr = librosa.load(str(local_in), sr=44100, mono=False)

    def _process_channel(ch):
        out = ch
        if abs(body.tempo_rate - 1.0) > 0.01:
            out = librosa.effects.time_stretch(out, rate=body.tempo_rate)
        if abs(body.semitones) > 0.05:
            out = librosa.effects.pitch_shift(out, sr=sr, n_steps=body.semitones)
        return out

    if y.ndim == 2:
        y_out = sf.np.stack([_process_channel(y[0]), _process_channel(y[1])], axis=1) if hasattr(sf, "np") else None
        if y_out is None:
            import numpy as np
            y_out = np.stack([_process_channel(y[0]), _process_channel(y[1])], axis=1)
    else:
        y_out = _process_channel(y)

    suffix = f"p{body.semitones:+.1f}_t{body.tempo_rate:.2f}".replace("+", "plus").replace("-", "minus")
    out_key = f"{stem.storage_key.rsplit('.', 1)[0]}_{suffix}.wav"
    out_path = storage.local_path_for(out_key)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), y_out, sr, subtype="PCM_16")
    storage.save_file(out_key, out_path, "audio/wav")

    return {
        "stem_id": stem_id,
        "semitones": body.semitones,
        "tempo_rate": body.tempo_rate,
        "stream_url": storage.get_signed_url(out_key),
    }
