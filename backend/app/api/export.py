"""Smart Export routes (MP3 320kbps, WAV 16-bit / 24-bit, Normalize, Metadata)."""

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AudioJob, ExportFile, RemixVersion, SourceTrack
from app.schemas.schemas import ExportRequest
from app.services.audio_engine import run_ffmpeg_master_and_export
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(prefix="/api/export", tags=["Smart Export"])


@router.get("/project/{project_id}")
def list_exports(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    items = (
        db.query(ExportFile)
        .filter(ExportFile.project_id == project_id)
        .order_by(ExportFile.created_at.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": e.id,
                "filename": e.filename,
                "format": e.format,
                "quality": e.quality,
                "sample_rate": e.sample_rate,
                "normalized": e.normalized,
                "mastering_preset": e.mastering_preset,
                "file_size_bytes": e.file_size_bytes,
                "duration_seconds": e.duration_seconds,
                "download_url": storage.get_signed_url(e.storage_key),
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in items
        ]
    }


@router.post("", status_code=201)
def export_audio(
    body: ExportRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    storage = StorageService()
    src_key = None
    default_title = "AI_DJ_Studio_Export"

    if body.remix_version_id:
        rv = db.query(RemixVersion).filter(RemixVersion.id == body.remix_version_id).first()
        if rv and rv.output_storage_key:
            src_key = rv.output_storage_key
            default_title = rv.name
    elif body.source_track_id:
        tr = db.query(SourceTrack).filter(SourceTrack.id == body.source_track_id).first()
        if tr:
            src_key = tr.storage_key
            default_title = tr.title

    if not src_key:
        raise HTTPException(status_code=404, detail="Chọn một bản Remix hoặc Track gốc để Export.")

    in_path = storage.ensure_local_copy(src_key)
    export_id = str(uuid.uuid4())
    safe_name = (body.title_metadata or default_title).replace(" ", "_")
    filename = f"{safe_name}_{body.quality}.{body.format}"
    out_key = f"projects/{body.project_id}/exports/{export_id}_{filename}"
    out_path = storage.local_path_for(out_key)

    job = AudioJob(
        project_id=body.project_id,
        job_type="export",
        status="processing",
        progress=30,
        payload=body.model_dump(),
    )
    db.add(job)
    db.commit()

    try:
        meta = run_ffmpeg_master_and_export(
            input_path=in_path,
            output_path=out_path,
            out_format=body.format,
            quality=body.quality,
            sample_rate=body.sample_rate,
            normalize=body.normalize,
            title=body.title_metadata or default_title,
            artist=body.artist_metadata,
            channels=body.channels,
            mastering_preset=body.mastering_preset,
            bypass_mastering=body.bypass_mastering,
        )
        res_id = quota_guard.reserve(meta["file_size_bytes"])
        try:
            storage.save_file(out_key, out_path, f"audio/{body.format}")
        finally:
            quota_guard.release(res_id)

        ef = ExportFile(
            id=export_id,
            project_id=body.project_id,
            remix_version_id=body.remix_version_id,
            filename=filename,
            format=body.format,
            quality=body.quality,
            sample_rate=body.sample_rate,
            normalized=body.normalize,
            mastering_preset=body.mastering_preset,
            storage_key=out_key,
            file_size_bytes=meta["file_size_bytes"],
            duration_seconds=meta["duration_seconds"],
        )
        db.add(ef)
        job.status = "completed"
        job.progress = 100
        job.result = {"export_id": ef.id, "filename": filename, "size": meta["file_size_bytes"]}
        db.commit()
        db.refresh(ef)

        return {
            "id": ef.id,
            "job_id": job.id,
            "filename": ef.filename,
            "format": ef.format,
            "quality": ef.quality,
            "sample_rate": ef.sample_rate,
            "file_size_bytes": ef.file_size_bytes,
            "duration_seconds": ef.duration_seconds,
            "peak_dbfs": meta.get("peak_dbfs"),
            "rms_dbfs": meta.get("rms_dbfs"),
            "approx_lufs": meta.get("approx_lufs"),
            "clipping_detected": meta.get("clipping_detected"),
            "download_url": storage.get_signed_url(ef.storage_key),
        }
    except Exception as exc:
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=500, detail=f"Export thất bại: {exc}") from exc


@router.post("/async", status_code=202)
def enqueue_async_export(
    body: ExportRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    """Enqueue an asynchronous export job (WAV / MP3 / FLAC) for the background worker."""
    if not body.remix_version_id and not body.source_track_id:
        raise HTTPException(status_code=400, detail="Cần chọn remix_version_id hoặc source_track_id")
    job = AudioJob(
        project_id=body.project_id,
        job_type="export",
        status="queued",
        progress=0,
        current_stage="queued",
        payload=body.model_dump(),
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {
        "job_id": job.id,
        "status": job.status,
        "job_type": job.job_type,
        "format": body.format,
    }
