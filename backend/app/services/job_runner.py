"""Database-backed asynchronous job manager (zero-cost, no Redis required)."""

from __future__ import annotations

import asyncio
from typing import Any, Awaitable, Callable

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.entities import AudioJob, utcnow


def create_job(
    db: Session,
    job_type: str,
    project_id: str | None = None,
    payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
) -> AudioJob:
    """Create or return an existing idempotent job."""
    if idempotency_key:
        existing = db.query(AudioJob).filter(AudioJob.idempotency_key == idempotency_key).first()
        if existing and existing.status in {"pending", "queued", "processing", "completed"}:
            return existing

    job = AudioJob(
        project_id=project_id,
        job_type=job_type,
        status="queued",
        progress=0,
        idempotency_key=idempotency_key,
        payload=payload or {},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


async def run_job_async(
    job_id: str,
    worker_fn: Callable[[Session, AudioJob], Awaitable[dict[str, Any]] | dict[str, Any]],
    timeout_seconds: int = 300,
) -> None:
    """Execute a job asynchronously with timeout and error tracking."""
    db = SessionLocal()
    try:
        job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
        if not job or job.status == "cancelled":
            return
        job.status = "processing"
        job.progress = 20
        job.started_at = utcnow()
        db.commit()

        async def _exec() -> dict[str, Any]:
            res = worker_fn(db, job)
            if asyncio.iscoroutine(res):
                return await res
            return res

        result = await asyncio.wait_for(_exec(), timeout=timeout_seconds)
        db.refresh(job)
        if job.status != "cancelled":
            job.status = "completed"
            job.progress = 100
            job.result = result
            job.completed_at = utcnow()
            db.commit()
    except TimeoutError:
        job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = f"Tác vụ vượt quá thời gian giới hạn ({timeout_seconds}s)."
            job.completed_at = utcnow()
            db.commit()
    except Exception as exc:
        job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.completed_at = utcnow()
            db.commit()
    finally:
        db.close()
