"""Milestone M2: Real Backblaze B2 End-to-End, Streaming Range, Quota Guard, Fallback & Security Tests."""

import io
import subprocess
import time

from fastapi import HTTPException
from fastapi.testclient import TestClient
import httpx
import numpy as np
import pytest
import soundfile as sf

from app.core.config import Settings, get_settings
from app.main import app
from app.services.quota_guard import (
    APP_QUOTA_BYTES,
    MAX_CONCURRENT_UPLOADS,
    StorageQuotaGuard,
)
from app.services.storage import StorageService


def _make_wav_bytes(duration_sec: float = 2.0) -> bytes:
    sr = 44100
    n = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n, endpoint=False)
    sig = 0.4 * np.sin(2 * np.pi * 220.0 * t)
    buf = io.BytesIO()
    sf.write(buf, sig.astype(np.float32), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _make_mp3_bytes(tmp_path) -> bytes:
    wav_p = tmp_path / "src.wav"
    mp3_p = tmp_path / "src.mp3"
    wav_p.write_bytes(_make_wav_bytes(2.0))
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(wav_p), "-c:a", "libmp3lame", "-b:a", "192k", str(mp3_p)],
        capture_output=True,
        check=True,
    )
    return mp3_p.read_bytes()


def _auth_headers(client: TestClient) -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_quota_guard_rules_and_fail_closed(monkeypatch):
    guard = StorageQuotaGuard()
    local_settings = Settings(STORAGE_PROVIDER="local", LOCAL_STORAGE_DIR="./storage", MAX_UPLOAD_MB=100)

    # 1. File > 100MB rejected
    with pytest.raises(HTTPException) as exc_100:
        guard.reserve(101 * 1024 * 1024, local_settings)
    assert exc_100.value.status_code == 413

    # 2. Concurrent upload limit (max 2)
    r1 = guard.reserve(1024, local_settings)
    r2 = guard.reserve(1024, local_settings)
    with pytest.raises(HTTPException) as exc_conc:
        guard.reserve(1024, local_settings)
    assert exc_conc.value.status_code == 429
    guard.release(r1)
    guard.release(r2)

    # 3. Quota exceeded (8 GB)
    monkeypatch.setattr(StorageService, "get_actual_usage_bytes", lambda self: APP_QUOTA_BYTES - 500)
    with pytest.raises(HTTPException) as exc_quota:
        guard.reserve(1000, local_settings)
    assert exc_quota.value.status_code == 507

    # 4. Fail-closed when storage usage cannot be determined
    def _boom(self):
        raise RuntimeError("B2 unreachable")

    monkeypatch.setattr(StorageService, "get_actual_usage_bytes", _boom)
    with pytest.raises(HTTPException) as exc_fc:
        guard.reserve(1024, local_settings)
    assert exc_fc.value.status_code == 503


def test_strict_provider_no_silent_fallback():
    # B2 configured as provider without credentials must raise RuntimeError (no silent fallback)
    bad_b2 = Settings(STORAGE_PROVIDER="b2", S3_ENDPOINT_URL="", S3_ACCESS_KEY_ID="", S3_SECRET_ACCESS_KEY="")
    with pytest.raises(RuntimeError):
        StorageService(bad_b2)

    # Local provider works explicitly
    local_cfg = Settings(STORAGE_PROVIDER="local", LOCAL_STORAGE_DIR="./storage")
    st = StorageService(local_cfg)
    assert st.provider_name == "local"
    url = st.get_signed_url("test/sample.wav", expires_in=60)
    assert "/api/media/stream" in url


def test_real_b2_end_to_end_upload_range_render_export_and_cleanup(tmp_path):
    settings = get_settings()
    if settings.storage_provider != "b2" or not settings.s3_configured:
        pytest.skip("Backblaze B2 chưa được cấu hình trong .env")

    created_keys: list[str] = []
    storage = StorageService(settings)

    with TestClient(app) as client:
        headers = _auth_headers(client)

        # Create isolated test project
        p_resp = client.post(
            "/api/projects",
            headers=headers,
            json={"name": "M2 B2 Verification", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
        )
        assert p_resp.status_code == 201
        project_id = p_resp.json()["id"]

        # 1. Malicious disguised file rejected before B2
        bad_up = client.post(
            "/api/tracks/upload",
            headers=headers,
            data={"project_id": project_id, "title": "Evil HTML"},
            files={"file": ("evil.mp3", b"<html><body>not audio</body></html>", "audio/mpeg")},
        )
        assert bad_up.status_code == 400

        # 2. Real WAV upload -> B2
        wav_bytes = _make_wav_bytes(2.0)
        up_wav = client.post(
            "/api/tracks/upload",
            headers=headers,
            data={"project_id": project_id, "title": "M2 Test WAV"},
            files={"file": ("m2_test.wav", wav_bytes, "audio/wav")},
        )
        assert up_wav.status_code == 201
        wav_track = up_wav.json()
        wav_key = f"projects/{project_id}/sources/{wav_track['id']}.wav"
        created_keys.append(wav_key)

        # Duplicate upload rejected (409)
        dup_wav = client.post(
            "/api/tracks/upload",
            headers=headers,
            data={"project_id": project_id, "title": "M2 Test WAV"},
            files={"file": ("m2_test.wav", wav_bytes, "audio/wav")},
        )
        assert dup_wav.status_code == 409

        # 3. Real MP3 upload -> B2
        mp3_bytes = _make_mp3_bytes(tmp_path)
        up_mp3 = client.post(
            "/api/tracks/upload",
            headers=headers,
            data={"project_id": project_id, "title": "M2 Test MP3"},
            files={"file": ("m2_test.mp3", mp3_bytes, "audio/mpeg")},
        )
        assert up_mp3.status_code == 201
        mp3_track = up_mp3.json()
        created_keys.append(f"projects/{project_id}/sources/{mp3_track['id']}.mp3")

        # 4. Verify Presigned URL Streaming + HTTP Range Request (206 Partial Content) from B2
        stream_url = wav_track["stream_url"]
        assert "backblazeb2.com" in stream_url
        assert settings.s3_secret_access_key not in stream_url

        range_resp = httpx.get(stream_url, headers={"Range": "bytes=0-1023"}, timeout=20.0)
        assert range_resp.status_code == 206
        assert len(range_resp.content) == 1024
        assert "Content-Range" in range_resp.headers

        # 5. Expired local signed URL rejected
        exp_resp = client.get("/api/media/stream?key=nonexistent.wav&sig=deadbeef&exp=1")
        assert exp_resp.status_code == 403

        # 6. Multi-Track FFmpeg Render -> B2
        ed_resp = client.post(
            "/api/editor/render",
            headers=headers,
            json={
                "project_id": project_id,
                "output_format": "mp3",
                "tracks": [
                    {
                        "track_id": "t1",
                        "name": "M2 WAV Clip",
                        "volume": 0.9,
                        "pan": 0.0,
                        "muted": False,
                        "solo": False,
                        "fade_in": 0.1,
                        "fade_out": 0.1,
                        "clips": [
                            {
                                "id": "c1",
                                "label": "WAV",
                                "source_type": "source_track",
                                "source_id": wav_track["id"],
                                "clip_start": 0.0,
                                "clip_end": 1.5,
                                "timeline_position": 0.0,
                                "duration": 1.5,
                            }
                        ],
                    }
                ],
            },
        )
        assert ed_resp.status_code == 202
        job_id = ed_resp.json()["job_id"]
        job_data = None
        for _ in range(40):
            jr = client.get(f"/api/system/jobs/{job_id}", headers=headers)
            job_data = jr.json()
            if job_data["status"] in {"completed", "failed"}:
                break
            time.sleep(0.5)
        assert job_data is not None and job_data["status"] == "completed", job_data
        dl_url = job_data["result"]["download_url"]
        assert "backblazeb2.com" in dl_url
        dl_res = httpx.get(dl_url, timeout=20.0)
        assert dl_res.status_code == 200
        assert len(dl_res.content) == job_data["result"]["file_size_bytes"]

        # Track export key for cleanup
        export_id = job_data["result"]["export_id"]
        created_keys.append(f"projects/{project_id}/renders/{export_id}.mp3")

        # 7. Overview Quota Status reflects real B2 bucket
        ov = client.get("/api/system/overview", headers=headers).json()
        assert ov["quota"]["provider"] == "b2"
        assert ov["quota"]["quota_verified"] is True
        assert ov["quota"]["actual_bucket_bytes"] > 0

        # 8. Cleanup test objects on B2 & DB
        client.delete(f"/api/tracks/{wav_track['id']}", headers=headers)
        client.delete(f"/api/tracks/{mp3_track['id']}", headers=headers)
        for k in created_keys:
            try:
                storage.delete(k)
            except Exception:
                pass
        client.delete(f"/api/projects/{project_id}", headers=headers)
