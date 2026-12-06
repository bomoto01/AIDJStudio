"""Milestone M8 Final QA Tests: Production Config Validation, Health, Worker Loop & Concurrency."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings, get_settings
from app.main import app
from app.workers.main import run_worker_loop

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_m8_production_config_validation():
    bad_prod = Settings(APP_ENV="production")
    with pytest.raises(RuntimeError):
        bad_prod.validate_production_config()

    good_prod = Settings(
        APP_ENV="production",
        JWT_SECRET="a-very-strong-64-char-production-secret-key-for-aidjstudio-2026!!",
        OWNER_PASSWORD="StrongProdPassword!2026",
        SUPABASE_DATABASE_URL="postgresql+psycopg://user:pass@host:5432/postgres",
        STORAGE_PROVIDER="local",
    )
    assert good_prod.validate_production_config() == []


def test_m8_health_endpoints_and_worker_loop():
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    h_db = client.get("/health/database")
    assert h_db.status_code == 200
    assert h_db.json()["status"] == "ok"

    h_st = client.get("/health/storage")
    assert h_st.status_code == 200
    assert h_st.json()["status"] == "ok"

    # Standalone worker single-iteration smoke test
    run_worker_loop(poll_interval=0.1, max_iterations=1)


def test_m8_light_concurrency_reliability():
    headers = _auth_headers()

    def _hit(_idx: int) -> int:
        r = client.get("/api/library?q=Vinahouse", headers=headers)
        return r.status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(_hit, range(10)))

    assert all(code == 200 for code in statuses)


def test_m8_cloud_stem_separation_persistence(monkeypatch):
    import base64
    import io
    import numpy as np
    import soundfile as sf
    from app.services.cloud_ai import CloudStemAdapter

    headers = _auth_headers()
    proj = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "M8 Stem Persist", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
    ).json()
    pid = proj["id"]

    buf = io.BytesIO()
    sf.write(buf, np.zeros((4410, 2), dtype=np.float32), 44100, format="WAV", subtype="PCM_16")
    wav_bytes = buf.getvalue()
    up = client.post(
        "/api/tracks/upload",
        headers=headers,
        data={"project_id": pid, "title": "Stem Source"},
        files={"file": ("stem_src.wav", wav_bytes, "audio/wav")},
    )
    assert up.status_code == 201
    tid = up.json()["id"]

    b64_wav = base64.b64encode(wav_bytes).decode("ascii")

    async def fake_separate(self, audio_path, track_id):
        return {
            "ok": True,
            "status": "completed",
            "data": {"stems": {"vocals": b64_wav, "drums": b64_wav, "bass": b64_wav, "other": b64_wav}},
        }

    monkeypatch.setattr(CloudStemAdapter, "is_configured", lambda self: True)
    monkeypatch.setattr(CloudStemAdapter, "separate_stems", fake_separate)

    res = client.post(f"/api/stems/separate/{tid}", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "COMPLETED"
    assert len(data["items"]) == 4
    assert {it["stem_type"] for it in data["items"]} == {"vocals", "drums", "bass", "other"}

    client.delete(f"/api/projects/{pid}", headers=headers)
