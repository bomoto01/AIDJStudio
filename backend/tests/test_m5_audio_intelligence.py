"""Milestone M5 Tests: Audio Analysis Confidence, Manual Override, Multi-Zoom Waveform & Worker Analysis."""

import io
import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.main import app
from app.models.entities import AudioJob
from app.services.audio_engine import analyze_audio_file
from app.services.storage import StorageService
from app.workers.queue import claim_next_job, process_claimed_job


def _make_pulsed_wav(duration_sec: float = 4.0) -> bytes:
    sr = 44100
    n = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n, endpoint=False)
    sig = 0.25 * np.sin(2 * np.pi * 220.0 * t)
    for b in range(int(duration_sec * 2)):
        idx = int(b * 0.5 * sr)
        k_len = min(int(0.1 * sr), n - idx)
        if k_len > 0:
            kt = np.linspace(0, k_len / sr, k_len, endpoint=False)
            sig[idx : idx + k_len] += 0.6 * np.sin(2 * np.pi * 60.0 * kt) * np.exp(-kt * 18.0)
    buf = io.BytesIO()
    sf.write(buf, sig.astype(np.float32), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _auth_headers(client: TestClient) -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_silence_returns_unknown_key(tmp_path):
    p = tmp_path / "silence.wav"
    sf.write(str(p), np.zeros(44100, dtype=np.float32), 44100, subtype="PCM_16")
    res = analyze_audio_file(p)
    assert res["musical_key"] == "Unknown"
    assert res["key_confidence"] == 0.0


def test_m5_analysis_override_waveform_and_async_worker():
    storage = StorageService()
    with TestClient(app) as client:
        headers = _auth_headers(client)
        p_resp = client.post(
            "/api/projects",
            headers=headers,
            json={"name": "M5 Intelligence Test", "genre": "vinahouse", "target_bpm": 120.0, "target_key": "Am"},
        )
        assert p_resp.status_code == 201
        project_id = p_resp.json()["id"]

        up_resp = client.post(
            "/api/tracks/upload",
            headers=headers,
            data={"project_id": project_id, "title": "M5 Test Loop"},
            files={"file": ("m5_loop.wav", _make_pulsed_wav(4.0), "audio/wav")},
        )
        assert up_resp.status_code == 201
        track_id = up_resp.json()["id"]

        # 1. Analyze track (auto)
        an1 = client.post(f"/api/analysis/analyze/{track_id}", headers=headers)
        assert an1.status_code == 200
        d1 = an1.json()
        assert "energy_curve" in d1["analysis_meta"]
        assert d1["is_bpm_manual"] is False
        auto_bpm = d1["bpm"]

        # 2. Manual override preserves auto_bpm in analysis_meta
        ov = client.patch(
            f"/api/analysis/{track_id}",
            headers=headers,
            json={"bpm": 140.0, "musical_key": "Gm", "beat_offset_seconds": 0.12},
        )
        assert ov.status_code == 200
        d_ov = ov.json()
        assert d_ov["bpm"] == 140.0
        assert d_ov["musical_key"] == "Gm"
        assert d_ov["beat_offset_seconds"] == 0.12
        assert d_ov["is_bpm_manual"] is True
        assert d_ov["is_key_manual"] is True
        assert d_ov["analysis_meta"]["auto_bpm"] == auto_bpm

        # 3. Cached call with force=false keeps manual override
        an_cached = client.post(f"/api/analysis/analyze/{track_id}?force=false", headers=headers)
        assert an_cached.status_code == 200
        assert an_cached.json()["bpm"] == 140.0

        # 4. Multi-zoom waveform
        wf = client.get(f"/api/analysis/{track_id}/waveform?zoom=2", headers=headers)
        assert wf.status_code == 200
        assert len(wf.json()["peaks"]) >= 300

        # 5. Async worker analysis job
        enq = client.post(f"/api/analysis/{track_id}/async?force=true", headers=headers)
        assert enq.status_code == 202
        job_id = enq.json()["job_id"]

        with SessionLocal() as db:
            job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
            assert job is not None
            job.status = "running"
            job.worker_id = "m5-test-worker"
            db.commit()
            process_claimed_job(db, job, "m5-test-worker")
            db.refresh(job)
            assert job.status == "completed"
            assert "analysis_id" in job.result
            db.delete(job)
            db.commit()

        # Cleanup
        client.delete(f"/api/tracks/{track_id}", headers=headers)
        try:
            storage.delete(f"projects/{project_id}/sources/{track_id}.wav")
        except Exception:
            pass
        client.delete(f"/api/projects/{project_id}", headers=headers)
