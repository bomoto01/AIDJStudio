"""PostgreSQL-backed Job Queue (SKIP LOCKED), Heartbeat, Retry & Stale Job Recovery."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ProcessingError, StudioError, ValidationError
from app.core.logging import logger
from app.models.entities import AudioJob, ExportFile, RemixVersion, SourceTrack, WorkerHeartbeat, utcnow
from app.services.audio_engine import run_ffmpeg_master_and_export
from app.services.audio_provider import DefaultAudioProcessingProvider
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService


def update_heartbeat(db: Session, worker_id: str, status: str, current_job_id: str | None = None) -> None:
    hb = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == worker_id).first()
    now = utcnow()
    if hb:
        hb.status = status
        hb.current_job_id = current_job_id
        hb.last_heartbeat = now
    else:
        db.add(
            WorkerHeartbeat(
                worker_id=worker_id,
                status=status,
                current_job_id=current_job_id,
                last_heartbeat=now,
                meta={},
            )
        )
    db.commit()


def recover_stale_jobs(db: Session, stale_after_seconds: int = 600) -> int:
    """Safely recover interrupted running/processing jobs whose worker heartbeat is stale or absent."""
    cutoff = utcnow() - timedelta(seconds=stale_after_seconds)
    active_workers = {
        w.worker_id
        for w in db.query(WorkerHeartbeat).filter(WorkerHeartbeat.last_heartbeat >= cutoff).all()
    }
    stuck_jobs = (
        db.query(AudioJob)
        .filter(AudioJob.status.in_(["running", "processing"]))
        .all()
    )
    recovered = 0
    for job in stuck_jobs:
        if job.worker_id and job.worker_id in active_workers:
            continue
        if job.retries < job.max_retries:
            job.retries += 1
            job.status = "retrying"
            job.current_stage = "recovered_after_restart"
            job.next_retry_at = utcnow() + timedelta(seconds=5)
            job.worker_id = None
        else:
            job.status = "failed"
            job.current_stage = "stale_worker_timeout"
            job.error_message = "Tác vụ bị gián đoạn quá lâu và đã hết số lần thử lại."
            job.completed_at = utcnow()
        recovered += 1
    if recovered:
        db.commit()
        logger.log("info", "worker.recovered_stale_jobs", count=recovered)
    return recovered


def claim_next_job(db: Session, worker_id: str) -> AudioJob | None:
    """Claim the next queued or due retrying job safely (FOR UPDATE SKIP LOCKED on PostgreSQL)."""
    now = utcnow()
    q = (
        db.query(AudioJob)
        .filter(
            or_(
                AudioJob.status == "queued",
                (AudioJob.status == "retrying") & ((AudioJob.next_retry_at.is_(None)) | (AudioJob.next_retry_at <= now)),
            )
        )
        .order_by(AudioJob.created_at.asc())
    )

    if db.bind and db.bind.dialect.name == "postgresql":
        job = q.with_for_update(skip_locked=True).first()
    else:
        job = q.first()

    if not job:
        return None

    job.status = "running"
    job.current_stage = "claimed"
    job.worker_id = worker_id
    job.started_at = job.started_at or now
    job.progress = max(job.progress, 5)
    db.commit()
    db.refresh(job)
    return job


def is_job_cancelled(db: Session, job_id: str) -> bool:
    row = db.query(AudioJob.status).filter(AudioJob.id == job_id).first()
    return bool(row and row[0] == "cancelled")


def process_claimed_job(
    db: Session,
    job: AudioJob,
    worker_id: str,
    settings: Settings | None = None,
) -> None:
    """Execute a claimed AudioJob with cancellation checks, idempotency, and exponential backoff retry."""
    cfg = settings or get_settings()
    storage = StorageService(cfg)
    provider = DefaultAudioProcessingProvider(cfg)
    payload = job.payload or {}

    try:
        if is_job_cancelled(db, job.id):
            return

        if job.job_type == "audio_analysis":
            track_id = payload.get("track_id")
            tr = db.query(SourceTrack).filter(SourceTrack.id == track_id).first()
            if not tr:
                raise ValidationError("Không tìm thấy track để phân tích.")
            job.current_stage = "analyzing_audio"
            job.progress = 40
            db.commit()

            local_p = storage.ensure_local_copy(tr.storage_key)
            if is_job_cancelled(db, job.id):
                return
            res = provider.analyze_audio(local_p)
            from app.api.analysis import save_analysis_result
            analysis = save_analysis_result(db, tr.id, res)
            job.result = {
                "analysis_id": analysis.id,
                "bpm": res["bpm"],
                "musical_key": res["musical_key"],
                "energy": res["energy"],
            }

        elif job.job_type == "stem_separation":
            if not provider.stem_adapter.is_configured():
                job.status = "failed"
                job.current_stage = "not_configured"
                job.error_message = "Cloud GPU Stem Worker chưa được cấu hình (not_configured)."
                job.completed_at = utcnow()
                db.commit()
                return

        elif job.job_type == "export":
            existing_export = (
                db.query(ExportFile)
                .filter(ExportFile.project_id == job.project_id, ExportFile.mastering_preset == f"export_job:{job.id}")
                .first()
            )
            if existing_export:
                url = storage.get_signed_url(existing_export.storage_key)
                job.result = {
                    "export_id": existing_export.id,
                    "filename": existing_export.filename,
                    "format": existing_export.format,
                    "file_size_bytes": existing_export.file_size_bytes,
                    "duration_seconds": existing_export.duration_seconds,
                    "download_url": url,
                }
            else:
                src_key = None
                default_title = "AI DJ STUDIO Export"
                if payload.get("remix_version_id"):
                    rv = db.query(RemixVersion).filter(RemixVersion.id == payload["remix_version_id"]).first()
                    if not rv or not rv.output_storage_key:
                        raise ValidationError("Không tìm thấy bản Remix để export.")
                    src_key = rv.output_storage_key
                    default_title = rv.name
                elif payload.get("source_track_id"):
                    tr = db.query(SourceTrack).filter(SourceTrack.id == payload["source_track_id"]).first()
                    if not tr:
                        raise ValidationError("Không tìm thấy Source Track để export.")
                    src_key = tr.storage_key
                    default_title = tr.original_filename
                else:
                    raise ValidationError("Thiếu remix_version_id hoặc source_track_id.")

                in_path = storage.ensure_local_copy(src_key)
                export_id = str(uuid.uuid4())
                out_fmt = str(payload.get("format", "mp3"))
                filename = f"aidjstudio_{export_id[:8]}.{out_fmt}"
                out_key = f"exports/{job.project_id}/{filename}"
                out_path = storage.local_path_for(out_key)

                job.current_stage = "mastering_export"
                job.progress = 55
                db.commit()

                meta = run_ffmpeg_master_and_export(
                    input_path=in_path,
                    output_path=out_path,
                    out_format=out_fmt,
                    quality=str(payload.get("quality", "320kbps")),
                    sample_rate=int(payload.get("sample_rate", 44100)),
                    normalize=bool(payload.get("normalize", True)),
                    title=str(payload.get("title_metadata") or default_title),
                    artist=str(payload.get("artist_metadata") or "AI DJ STUDIO"),
                    channels=str(payload.get("channels", "stereo")),
                    mastering_preset=str(payload.get("mastering_preset", "club")),
                    bypass_mastering=bool(payload.get("bypass_mastering", False)),
                )
                res_id = quota_guard.reserve(meta["file_size_bytes"])
                try:
                    storage.save_file(out_key, out_path, f"audio/{out_fmt}")
                finally:
                    quota_guard.release(res_id)

                ef = ExportFile(
                    id=export_id,
                    project_id=job.project_id,
                    remix_version_id=payload.get("remix_version_id"),
                    filename=filename,
                    format=out_fmt,
                    quality=str(payload.get("quality", "320kbps")),
                    sample_rate=int(payload.get("sample_rate", 44100)),
                    normalized=bool(payload.get("normalize", True)),
                    mastering_preset=f"export_job:{job.id}",
                    storage_key=out_key,
                    file_size_bytes=meta["file_size_bytes"],
                    duration_seconds=meta["duration_seconds"],
                )
                db.add(ef)
                db.flush()
                url = storage.get_signed_url(out_key)
                job.result = {
                    "export_id": ef.id,
                    "filename": ef.filename,
                    "format": ef.format,
                    "file_size_bytes": ef.file_size_bytes,
                    "duration_seconds": ef.duration_seconds,
                    "peak_dbfs": meta.get("peak_dbfs"),
                    "rms_dbfs": meta.get("rms_dbfs"),
                    "approx_lufs": meta.get("approx_lufs"),
                    "clipping_detected": meta.get("clipping_detected"),
                    "download_url": url,
                }

        elif job.job_type == "multitrack_render":
            tracks_cfg = payload.get("tracks") or []
            out_format = payload.get("output_format", "wav")
            if not tracks_cfg:
                raise ValidationError("Không có track nào trong payload render.")

            # Idempotency: reuse existing export if already rendered for this job
            existing_export = (
                db.query(ExportFile)
                .filter(ExportFile.project_id == job.project_id, ExportFile.mastering_preset == f"job:{job.id}")
                .first()
            )
            if existing_export:
                url = storage.get_signed_url(existing_export.storage_key)
                job.result = {
                    "export_id": existing_export.id,
                    "filename": existing_export.filename,
                    "format": existing_export.format,
                    "duration_seconds": existing_export.duration_seconds,
                    "file_size_bytes": existing_export.file_size_bytes,
                    "stream_url": url,
                    "download_url": url,
                }
            else:
                job.current_stage = "resolving_sources"
                job.progress = 30
                db.commit()

                ffmpeg_clips = []
                for tr in tracks_cfg:
                    if tr.get("muted"):
                        continue
                    for cl in tr.get("clips", []):
                        key = cl.get("storage_key")
                        if not key:
                            continue
                        local_p = storage.ensure_local_copy(key)
                        ffmpeg_clips.append({**cl, "path": str(local_p), "volume": tr.get("volume", 0.85), "pan": tr.get("pan", 0.0)})

                if is_job_cancelled(db, job.id):
                    return
                job.current_stage = "ffmpeg_rendering"
                job.progress = 60
                db.commit()

                render_id = str(uuid.uuid4())
                filename = f"worker_render_{render_id[:8]}.{out_format}"
                out_key = f"projects/{job.project_id}/renders/{render_id}.{out_format}"
                out_path = storage.local_path_for(out_key)

                meta = provider.render_timeline(ffmpeg_clips, out_path, out_format)
                if is_job_cancelled(db, job.id):
                    return

                job.current_stage = "uploading_b2"
                job.progress = 85
                db.commit()

                res_id = quota_guard.reserve(meta["file_size_bytes"], cfg)
                try:
                    storage.save_file(out_key, out_path, f"audio/{out_format}")
                finally:
                    quota_guard.release(res_id)

                ef = ExportFile(
                    id=render_id,
                    project_id=job.project_id,
                    filename=filename,
                    format=out_format,
                    quality="320kbps" if out_format == "mp3" else "16bit",
                    sample_rate=meta["sample_rate"],
                    normalized=False,
                    mastering_preset=f"job:{job.id}",
                    storage_key=out_key,
                    file_size_bytes=meta["file_size_bytes"],
                    duration_seconds=meta["duration_seconds"],
                )
                db.add(ef)
                db.commit()
                url = storage.get_signed_url(out_key)
                job.result = {
                    "export_id": ef.id,
                    "filename": filename,
                    "format": out_format,
                    "duration_seconds": meta["duration_seconds"],
                    "file_size_bytes": meta["file_size_bytes"],
                    "stream_url": url,
                    "download_url": url,
                }

        else:
            job.current_stage = "completed_noop"
            job.result = {"acknowledged": True, "job_type": job.job_type}

        if not is_job_cancelled(db, job.id):
            job.status = "completed"
            job.current_stage = "completed"
            job.progress = 100
            job.completed_at = utcnow()
            db.commit()
            logger.log("info", "worker.job_completed", job_id=job.id, job_type=job.job_type, worker_id=worker_id)

    except (ValidationError, ProcessingError) as exc:
        # Non-retryable domain errors
        job.status = "failed"
        job.current_stage = "failed"
        job.error_message = exc.message
        job.completed_at = utcnow()
        db.commit()
        logger.log("error", "worker.job_failed_non_retryable", job_id=job.id, error=exc.message)

    except (StudioError, Exception) as exc:
        retryable = getattr(exc, "retryable", True)
        if retryable and job.retries < job.max_retries:
            job.retries += 1
            backoff_sec = min(60, (2 ** job.retries) * 5)
            job.status = "retrying"
            job.current_stage = "waiting_retry"
            job.error_message = str(exc)
            job.next_retry_at = utcnow() + timedelta(seconds=backoff_sec)
            job.worker_id = None
            db.commit()
            logger.log("warning", "worker.job_scheduled_retry", job_id=job.id, retries=job.retries, backoff_sec=backoff_sec)
        else:
            job.status = "failed"
            job.current_stage = "failed"
            job.error_message = str(exc)
            job.completed_at = utcnow()
            db.commit()
            logger.log("error", "worker.job_failed", job_id=job.id, error=str(exc))
