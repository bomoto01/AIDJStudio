"""Asynchronous Non-Destructive Multi-Track Timeline Render routes."""

import asyncio
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AudioJob, ExportFile, Project, RemixVersion, SampleAsset, SourceTrack
from app.schemas.schemas import EditorRenderRequest
from app.services.audio_engine import render_multitrack_timeline
from app.services.job_runner import create_job, run_job_async
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(prefix="/api/editor", tags=["Multi-Track Editor"])


def _resolve_source_key(db: Session, project_id: str, source_type: str, source_id: str) -> str:
    if source_type == "source_track":
        tr = db.query(SourceTrack).filter(SourceTrack.id == source_id, SourceTrack.project_id == project_id).first()
        if not tr:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy track nguồn {source_id} thuộc dự án.")
        return tr.storage_key
    if source_type == "remix_version":
        rv = db.query(RemixVersion).filter(RemixVersion.id == source_id, RemixVersion.project_id == project_id).first()
        if not rv or not rv.output_storage_key:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy bản remix {source_id} thuộc dự án.")
        return rv.output_storage_key
    if source_type == "sample_asset":
        sa = db.query(SampleAsset).filter(SampleAsset.id == source_id).first()
        if not sa:
            raise HTTPException(status_code=404, detail=f"Không tìm thấy sample {source_id}.")
        return sa.storage_key
    raise HTTPException(status_code=400, detail=f"Loại nguồn không hợp lệ: {source_type}")


@router.post("/render", status_code=202)
async def render_timeline(
    body: EditorRenderRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    has_solo = any(t.solo for t in body.tracks)
    resolved_clips: list[dict] = []

    for tr in body.tracks:
        if tr.muted or (has_solo and not tr.solo):
            continue
        for cl in tr.clips:
            key = _resolve_source_key(db, body.project_id, cl.source_type, cl.source_id)
            resolved_clips.append({
                "storage_key": key,
                "clip_start": cl.clip_start,
                "clip_end": cl.clip_end,
                "timeline_position": cl.timeline_position,
                "duration": cl.duration,
                "volume": tr.volume,
                "pan": tr.pan,
                "fade_in": tr.fade_in,
                "fade_out": tr.fade_out,
            })

    if not resolved_clips:
        raise HTTPException(status_code=400, detail="Không có clip nào đang bật (unmuted) để render.")

    job = create_job(
        db=db,
        job_type="multitrack_render",
        project_id=body.project_id,
        payload={"output_format": body.output_format, "clips_count": len(resolved_clips)},
        idempotency_key=body.idempotency_key,
    )

    if job.status in {"completed", "processing"}:
        return {"job_id": job.id, "status": job.status, "progress": job.progress, "result": job.result}

    async def _worker(worker_db: Session, worker_job: AudioJob) -> dict:
        storage = StorageService(settings)
        worker_job.progress = 35
        worker_db.commit()

        ffmpeg_clips = []
        for c in resolved_clips:
            local_p = storage.ensure_local_copy(c["storage_key"])
            ffmpeg_clips.append({**c, "path": str(local_p)})

        worker_job.progress = 60
        worker_db.commit()

        render_id = str(uuid.uuid4())
        filename = f"timeline_mix_{render_id[:8]}.{body.output_format}"
        out_key = f"projects/{body.project_id}/renders/{render_id}.{body.output_format}"
        out_path = storage.local_path_for(out_key)

        meta = render_multitrack_timeline(
            clips=ffmpeg_clips,
            output_path=out_path,
            out_format=body.output_format,
        )

        worker_job.progress = 85
        worker_db.commit()

        # Reserve quota before uploading to B2; keep local output intact if upload fails
        res_id = quota_guard.reserve(meta["file_size_bytes"], settings)
        try:
            storage.save_file(out_key, out_path, f"audio/{body.output_format}")
        finally:
            quota_guard.release(res_id)

        existing_ef = worker_db.query(ExportFile).filter(ExportFile.storage_key == out_key).first()
        if existing_ef:
            ef = existing_ef
        else:
            ef = ExportFile(
                id=render_id,
                project_id=body.project_id,
                filename=filename,
                format=body.output_format,
                quality="320kbps" if body.output_format == "mp3" else "16bit",
                sample_rate=meta["sample_rate"],
                normalized=False,
                mastering_preset="timeline_mix",
                storage_key=out_key,
                file_size_bytes=meta["file_size_bytes"],
                duration_seconds=meta["duration_seconds"],
            )
            worker_db.add(ef)
            worker_db.commit()

        signed_url = storage.get_signed_url(out_key)
        return {
            "export_id": ef.id,
            "filename": filename,
            "format": body.output_format,
            "duration_seconds": meta["duration_seconds"],
            "file_size_bytes": meta["file_size_bytes"],
            "stream_url": signed_url,
            "download_url": signed_url,
        }

    asyncio.create_task(run_job_async(job.id, _worker, timeout_seconds=settings.job_timeout_seconds))
    return {"job_id": job.id, "status": job.status, "progress": job.progress}
