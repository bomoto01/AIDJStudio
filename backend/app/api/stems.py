"""Cloud Stem Separation routes (Vocal, Drums, Bass, Other)."""

import base64
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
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
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")

    adapter = CloudStemAdapter()
    if not adapter.is_configured():
        return {
            "status": "PENDING_CONFIGURATION",
            "adapter": adapter.status_report(),
            "items": [],
        }

    storage = StorageService()
    local_file = storage.ensure_local_copy(track.storage_key)
    result = await adapter.separate_stems(local_file, track_id)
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
        if stem_type not in {"vocals", "drums", "bass", "other"} or not isinstance(b64_data, str):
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
    return {"status": "COMPLETED", "adapter": adapter.status_report(), "items": saved_items}
