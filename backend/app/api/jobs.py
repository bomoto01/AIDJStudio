"""Cloud Jobs, Resource Monitoring, Quotas, and App Settings routes."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AppSetting, AudioJob, BeatLibraryItem, ExportFile, Project, RemixVersion, SampleAsset, SourceTrack, WorkerHeartbeat
from app.schemas.schemas import SettingsUpdateRequest
from app.services.job_runner import create_job
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(tags=["System, Jobs & Monitoring"])


class JobSubmitRequest(BaseModel):
    project_id: str | None = None
    job_type: str = Field(min_length=2, max_length=48)
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = None


def _sanitize_error_message(msg: str | None) -> str | None:
    if not msg:
        return None
    line = msg.strip().splitlines()[0][:240]
    if "Traceback" in line or "postgresql" in line.lower() or "secret" in line.lower() or "http" in line.lower():
        return "Tác vụ gặp sự cố xử lý nội bộ. Vui lòng thử lại hoặc kiểm tra log backend."
    return line


def _serialize_job(j: AudioJob) -> dict[str, Any]:
    return {
        "id": j.id,
        "job_id": j.id,
        "project_id": j.project_id,
        "job_type": j.job_type,
        "status": j.status,
        "progress": j.progress,
        "current_stage": j.current_stage,
        "result": j.result or {},
        "error_message": _sanitize_error_message(j.error_message),
        "retries": j.retries,
        "retry_count": j.retries,
        "max_retries": j.max_retries,
        "worker_id": j.worker_id,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        "updated_at": j.updated_at.isoformat() if j.updated_at else None,
    }


@router.get("/api/jobs")
def list_jobs(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    q = db.query(AudioJob)
    if status and status != "all":
        q = q.filter(AudioJob.status == status)
    jobs = q.order_by(AudioJob.created_at.desc()).limit(limit).all()
    return {"items": [_serialize_job(j) for j in jobs]}


@router.post("/api/jobs", status_code=202)
def submit_job(
    body: JobSubmitRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    job = create_job(
        db=db,
        job_type=body.job_type,
        project_id=body.project_id,
        payload=body.payload,
        idempotency_key=body.idempotency_key,
    )
    return {"job_id": job.id, "status": job.status}


@router.get("/api/jobs/{job_id}")
def get_job_by_id(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ.")
    return _serialize_job(job)


@router.post("/api/jobs/{job_id}/cancel")
def cancel_job_standard(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ.")
    if job.status in {"completed", "failed"}:
        raise HTTPException(status_code=400, detail="Không thể hủy tác vụ đã kết thúc.")
    job.status = "cancelled"
    job.current_stage = "cancelled"
    db.commit()
    return _serialize_job(job)


@router.post("/api/jobs/{job_id}/retry")
def retry_job_standard(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ.")
    if job.retries >= job.max_retries:
        raise HTTPException(status_code=400, detail="Đã vượt quá số lần thử lại tối đa.")
    job.retries += 1
    job.status = "queued"
    job.current_stage = "queued_for_retry"
    job.error_message = None
    job.next_retry_at = None
    db.commit()
    return _serialize_job(job)


@router.get("/api/system/overview")
def system_overview(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    storage = StorageService(settings)
    quota = quota_guard.get_status(settings)
    used_bytes = quota["actual_bucket_bytes"] if quota["quota_verified"] else storage.total_local_bytes()
    max_bytes = quota["application_quota_bytes"]

    jobs = db.query(AudioJob).order_by(AudioJob.created_at.desc()).limit(20).all()
    projects = db.query(Project).filter(Project.is_archived.is_(False)).order_by(Project.updated_at.desc()).limit(6).all()

    return {
        "stats": {
            "projects_count": db.query(Project).count(),
            "tracks_count": db.query(SourceTrack).count(),
            "remixes_count": db.query(RemixVersion).count(),
            "exports_count": db.query(ExportFile).count(),
            "storage_used_bytes": used_bytes,
            "storage_quota_bytes": max_bytes,
            "storage_provider": storage.provider_name,
        },
        "quota": quota,
        "capabilities": settings.get_capabilities(),
        "recent_projects": [
            {
                "id": p.id,
                "name": p.name,
                "genre": p.genre,
                "target_bpm": p.target_bpm,
                "target_key": p.target_key,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            }
            for p in projects
        ],
        "recent_jobs": [
            {
                "id": j.id,
                "project_id": j.project_id,
                "job_type": j.job_type,
                "status": j.status,
                "progress": j.progress,
                "error_message": j.error_message,
                "retries": j.retries,
                "created_at": j.created_at.isoformat() if j.created_at else None,
            }
            for j in jobs
        ],
    }


@router.get("/api/system/jobs/{job_id}")
def get_job_status(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    return get_job_by_id(job_id, owner_email, db)


@router.post("/api/system/jobs/{job_id}/cancel")
def cancel_job(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    return cancel_job_standard(job_id, owner_email, db)


@router.post("/api/system/jobs/{job_id}/retry")
def retry_job(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    return retry_job_standard(job_id, owner_email, db)


@router.get("/api/system/settings")
def get_app_settings(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    rows = db.query(AppSetting).all()
    saved = {r.key: r.value for r in rows}
    return {
        "settings": saved,
        "capabilities": settings.get_capabilities(),
        "limits": {
            "max_upload_mb": settings.max_upload_mb,
            "max_cloud_storage_mb": settings.max_cloud_storage_mb,
            "job_timeout_seconds": settings.job_timeout_seconds,
        },
    }


@router.put("/api/system/settings")
def update_app_settings(
    body: SettingsUpdateRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    for key, value in body.settings.items():
        row = db.query(AppSetting).filter(AppSetting.key == key).first()
        if row:
            row.value = value if isinstance(value, dict) else {"value": value}
        else:
            db.add(AppSetting(key=key, value=value if isinstance(value, dict) else {"value": value}))
    db.commit()
    return {"updated": True}


@router.get("/api/storage/files")
def list_storage_files(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    quota = quota_guard.get_status(settings)
    files: list[dict[str, Any]] = []

    for tr in db.query(SourceTrack).order_by(SourceTrack.created_at.desc()).limit(100).all():
        files.append({
            "id": tr.id,
            "name": tr.original_filename,
            "file_type": "source_track",
            "project_id": tr.project_id,
            "size_bytes": tr.file_size_bytes,
            "storage_key": tr.storage_key,
            "status": "protected_source",
            "created_at": tr.created_at.isoformat() if tr.created_at else None,
        })
    for ex in db.query(ExportFile).order_by(ExportFile.created_at.desc()).limit(100).all():
        files.append({
            "id": ex.id,
            "name": ex.filename,
            "file_type": f"export_{ex.format}",
            "project_id": ex.project_id,
            "size_bytes": ex.file_size_bytes,
            "storage_key": ex.storage_key,
            "status": "active_export",
            "created_at": ex.created_at.isoformat() if ex.created_at else None,
        })
    for sa in db.query(SampleAsset).order_by(SampleAsset.created_at.desc()).limit(100).all():
        files.append({
            "id": sa.id,
            "name": sa.name,
            "file_type": "generated_sample",
            "project_id": sa.project_id,
            "size_bytes": sa.file_size_bytes,
            "storage_key": sa.storage_key,
            "status": "active_asset",
            "created_at": sa.created_at.isoformat() if sa.created_at else None,
        })

    return {
        "quota": quota,
        "files": files,
    }


@router.post("/api/storage/cleanup")
def cleanup_unreferenced_local_temp(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    """Safely remove only local temporary/unreferenced cache files; never deletes referenced or source files."""
    referenced_keys: set[str] = set()
    for row in db.query(SourceTrack.storage_key).all():
        if row[0]:
            referenced_keys.add(row[0])
    for row in db.query(ExportFile.storage_key).all():
        if row[0]:
            referenced_keys.add(row[0])
    for row in db.query(SampleAsset.storage_key).all():
        if row[0]:
            referenced_keys.add(row[0])
    for row in db.query(RemixVersion.output_storage_key).all():
        if row[0]:
            referenced_keys.add(row[0])
    for row in db.query(BeatLibraryItem.storage_key).all():
        if row[0]:
            referenced_keys.add(row[0])

    storage = StorageService(settings)
    root = Path(settings.local_storage_dir).resolve()
    removed_count = 0
    freed_bytes = 0
    if root.exists():
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if rel not in referenced_keys and (rel.startswith("tmp/") or rel.startswith("cache/") or p.suffix == ".tmp"):
                size = p.stat().st_size
                p.unlink(missing_ok=True)
                removed_count += 1
                freed_bytes += size

    return {
        "removed_files": removed_count,
        "freed_bytes": freed_bytes,
        "provider": storage.provider_name,
    }
