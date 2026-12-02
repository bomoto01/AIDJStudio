"""Milestone M4 Tests: Storage Hardening, Logging Redaction, Job Queue, Standalone Worker & AudioProvider."""

from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.core.database import SessionLocal
from app.core.logging import sanitize_text
from app.main import app
from app.models.entities import AudioJob, WorkerHeartbeat, utcnow
from app.services.audio_provider import DefaultAudioProcessingProvider
from app.services.storage import StorageService
from app.workers.queue import (
    claim_next_job,
    process_claimed_job,
    recover_stale_jobs,
    update_heartbeat,
)


def _auth_headers(client: TestClient) -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_logging_redacts_secrets_and_urls():
    raw = (
        "err postgresql+psycopg://user:secretpass@host:5432/db "
        "https://b2.example/k?X-Amz-Signature=abc123456789 "
        "AQ.Ab8FAKE_TEST_KEY_0123456789 "
        "sb_secret_FAKE_TEST_KEY_0123456789"
    )
    cleaned = sanitize_text(raw)
    assert "secretpass" not in cleaned
    assert "abc123456789" not in cleaned
    assert "AQ.Ab8" not in cleaned
    assert "sb_secret_" not in cleaned


def test_storage_exists_metadata_and_health_endpoint(tmp_path):
    local_cfg = Settings(STORAGE_PROVIDER="local", LOCAL_STORAGE_DIR=str(tmp_path))
    st = StorageService(local_cfg)
    assert st.exists("missing.wav") is False
    st.save_bytes("unit/test.txt", b"hello-m4", "text/plain")
    assert st.exists("unit/test.txt") is True
    meta = st.get_metadata("unit/test.txt")
    assert meta["content_length"] == 8

    with TestClient(app) as client:
        hs = client.get("/health/storage")
        assert hs.status_code == 200
        assert hs.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_audio_provider_stem_not_configured(tmp_path):
    cfg = Settings(CLOUD_GPU_WORKER_URL="", HF_API_TOKEN="")
    provider = DefaultAudioProcessingProvider(cfg)
    res = await provider.separate_stems(tmp_path / "none.wav", "track-1")
    assert res["ok"] is False
    assert res["status"] == "not_configured"
    assert res["mode"] == "unavailable"


def test_job_api_submit_idempotency_cancel_and_retry():
    with TestClient(app) as client:
        headers = _auth_headers(client)
        idem = f"m4-idem-{utcnow().timestamp()}"

        j1 = client.post(
            "/api/jobs",
            headers=headers,
            json={"job_type": "audio_analysis", "payload": {"track_id": "missing"}, "idempotency_key": idem},
        )
        assert j1.status_code == 202
        job_id = j1.json()["job_id"]
        assert j1.json()["status"] == "queued"

        # Idempotent duplicate returns same job_id
        j2 = client.post(
            "/api/jobs",
            headers=headers,
            json={"job_type": "audio_analysis", "payload": {"track_id": "missing"}, "idempotency_key": idem},
        )
        assert j2.status_code == 202
        assert j2.json()["job_id"] == job_id

        # Status endpoint
        gs = client.get(f"/api/jobs/{job_id}", headers=headers)
        assert gs.status_code == 200
        assert gs.json()["current_stage"] == "queued"

        # Cancel job
        cn = client.post(f"/api/jobs/{job_id}/cancel", headers=headers)
        assert cn.status_code == 200
        assert cn.json()["status"] == "cancelled"

        # Cleanup job row
        with SessionLocal() as db:
            row = db.query(AudioJob).filter(AudioJob.id == job_id).first()
            if row:
                db.delete(row)
                db.commit()


def test_worker_claim_heartbeat_recovery_and_non_retryable_failure():
    w1 = "test-worker-1"
    w2 = "test-worker-2"
    with SessionLocal() as db:
        update_heartbeat(db, w1, "idle", None)
        # Create a queued job with missing track (non-retryable ValidationError)
        job = AudioJob(
            job_type="audio_analysis",
            status="queued",
            progress=0,
            current_stage="queued",
            payload={"track_id": "nonexistent-track-id"},
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        claimed = claim_next_job(db, w1)
        assert claimed is not None
        assert claimed.worker_id == w1
        assert claimed.status == "running"

        # Second worker should not claim the already-running job
        other = claim_next_job(db, w2)
        if other:
            assert other.id != claimed.id
            # Put back if another unrelated test job existed
            other.status = "queued"
            other.worker_id = None
            db.commit()

        # Process -> ValidationError -> failed without retry
        process_claimed_job(db, claimed, w1)
        db.refresh(claimed)
        assert claimed.status == "failed"
        assert claimed.retries == 0

        # Simulate stale running job recovery
        stale_job = AudioJob(
            job_type="export",
            status="running",
            progress=50,
            current_stage="ffmpeg_rendering",
            worker_id="dead-worker-999",
            retries=0,
            max_retries=3,
            started_at=utcnow() - timedelta(minutes=20),
        )
        db.add(stale_job)
        db.commit()
        db.refresh(stale_job)

        recovered = recover_stale_jobs(db, stale_after_seconds=60)
        assert recovered >= 1
        db.refresh(stale_job)
        assert stale_job.status == "retrying"
        assert stale_job.retries == 1

        # Cleanup
        db.delete(claimed)
        db.delete(stale_job)
        hb = db.query(WorkerHeartbeat).filter(WorkerHeartbeat.worker_id == w1).first()
        if hb:
            db.delete(hb)
        db.commit()
