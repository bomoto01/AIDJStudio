"""Cloud Jobs, Resource Monitoring, Quotas, and App Settings routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AppSetting, AudioJob, ExportFile, Project, RemixVersion, SourceTrack
from app.schemas.schemas import SettingsUpdateRequest
from app.services.quota_guard import quota_guard
from app.services.storage import StorageService

router = APIRouter(prefix="/api/system", tags=["System, Jobs & Monitoring"])


@router.get("/overview")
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


@router.get("/jobs/{job_id}")
def get_job_status(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ.")
    return {
        "id": job.id,
        "project_id": job.project_id,
        "job_type": job.job_type,
        "status": job.status,
        "progress": job.progress,
        "result": job.result or {},
        "error_message": job.error_message,
        "retries": job.retries,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "updated_at": job.updated_at.isoformat() if job.updated_at else None,
    }


@router.post("/jobs/{job_id}/cancel")
def cancel_job(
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
    db.commit()
    return {"id": job.id, "status": job.status}


@router.post("/jobs/{job_id}/retry")
def retry_job(
    job_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tác vụ.")
    job.retries += 1
    job.status = "queued"
    job.error_message = None
    db.commit()
    return {"id": job.id, "status": job.status, "retries": job.retries}


@router.get("/settings")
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


@router.put("/settings")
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
