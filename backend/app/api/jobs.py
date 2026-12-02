"""Cloud Jobs, Resource Monitoring, Quotas, and App Settings routes."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AppSetting, AudioJob, ExportFile, Project, RemixVersion, SourceTrack, WorkerHeartbeat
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
        "error_message": j.error_message,
        "retries": j.retries,
        "retry_count": j.retries,
        "max_retries": j.max_retries,
        "worker_id": j.worker_id,
        "created_at": j.created_at.isoformat() if j.created_at else None,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        "updated_at": j.updated_at.isoformat() if j.updated_at else None,
    }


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
