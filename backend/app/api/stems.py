"""Cloud Stem Separation routes (Vocal, Drums, Bass, Other)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import SourceTrack, Stem
from app.services.cloud_ai import CloudStemAdapter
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

    return {"status": "COMPLETED", "result": result}
