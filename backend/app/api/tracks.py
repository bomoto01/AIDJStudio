"""Audio Import, Metadata Extraction, Signed URL Streaming, and Track Deletion."""

from pathlib import Path
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner, verify_signed_media_token
from app.models.entities import Project, SourceTrack, UsageLog
from app.services.audio_engine import extract_metadata_and_waveform, validate_audio_extension
from app.services.storage import StorageService

router = APIRouter(tags=["Tracks & Media"])


@router.get("/api/tracks/project/{project_id}")
def list_project_tracks(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    tracks = (
        db.query(SourceTrack)
        .filter(SourceTrack.project_id == project_id)
        .order_by(SourceTrack.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": t.id,
                "project_id": t.project_id,
                "title": t.title,
                "original_filename": t.original_filename,
                "format": t.format,
                "file_size_bytes": t.file_size_bytes,
                "duration_seconds": t.duration_seconds,
                "sample_rate": t.sample_rate,
                "channels": t.channels,
                "waveform_peaks": t.waveform_peaks or [],
                "stream_url": storage.get_signed_url(t.storage_key),
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in tracks
        ]
    }


@router.post("/api/tracks/upload", status_code=201)
async def upload_track(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    project_id: str = Form(...),
    title: str = Form(""),
    file: UploadFile = File(...),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    filename = file.filename or "audio.wav"
    try:
        ext = validate_audio_extension(filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="File tải lên rỗng.")
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File vượt quá giới hạn {settings.max_upload_mb} MB.")

    storage = StorageService(settings)
    track_id = str(uuid.uuid4())
    storage_key = f"projects/{project_id}/sources/{track_id}.{ext}"
    storage.save_bytes(storage_key, data, content_type=file.content_type or f"audio/{ext}")
    local_file = storage.ensure_local_copy(storage_key)

    try:
        meta = extract_metadata_and_waveform(local_file)
    except Exception as exc:
        storage.delete(storage_key)
        raise HTTPException(status_code=400, detail=f"File âm thanh không hợp lệ: {exc}") from exc

    track = SourceTrack(
        id=track_id,
        project_id=project_id,
        title=title.strip() or Path(filename).stem,
        original_filename=filename,
        format=ext,
        storage_key=storage_key,
        storage_provider=storage.provider_name,
        file_size_bytes=len(data),
        duration_seconds=meta["duration_seconds"],
        sample_rate=meta["sample_rate"],
        channels=meta["channels"],
        waveform_peaks=meta["waveform_peaks"],
    )
    db.add(track)
    db.add(
        UsageLog(
            action="track.upload",
            resource_type="storage",
            bytes_delta=len(data),
            meta={"project_id": project_id, "track_id": track_id},
        )
    )
    db.commit()
    db.refresh(track)

    return {
        "id": track.id,
        "project_id": track.project_id,
        "title": track.title,
        "format": track.format,
        "file_size_bytes": track.file_size_bytes,
        "duration_seconds": track.duration_seconds,
        "sample_rate": track.sample_rate,
        "channels": track.channels,
        "waveform_peaks": track.waveform_peaks,
        "stream_url": storage.get_signed_url(track.storage_key),
    }


@router.delete("/api/tracks/{track_id}")
def delete_track(
    track_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    track = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
    if not track:
        raise HTTPException(status_code=404, detail="Không tìm thấy track.")
    storage = StorageService()
    storage.delete(track.storage_key)
    db.delete(track)
    db.commit()
    return {"deleted": True, "id": track_id}


@router.get("/api/media/stream")
def stream_signed_media(
    key: str = Query(...),
    sig: str = Query(...),
    exp: int = Query(...),
):
    if not verify_signed_media_token(key, sig, exp):
        raise HTTPException(status_code=403, detail="Signed URL không hợp lệ hoặc đã hết hạn.")
    storage = StorageService()
    file_path = storage.local_path_for(key)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp phương tiện.")
    ext = file_path.suffix.lower().lstrip(".")
    media_map = {"mp3": "audio/mpeg", "wav": "audio/wav", "flac": "audio/flac", "mid": "audio/midi"}
    return FileResponse(path=str(file_path), media_type=media_map.get(ext, "application/octet-stream"), filename=file_path.name)
