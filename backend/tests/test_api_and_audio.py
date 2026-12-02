"""Comprehensive Backend Unit, Integration, Audio Engine & E2E Tests."""

import io
from pathlib import Path
import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def _make_test_wav_bytes(duration_sec: float = 4.0, bpm: float = 140.0) -> bytes:
    """Synthesize a real 140 BPM pulsed WAV file in memory for audio tests."""
    sr = 44100
    n = int(duration_sec * sr)
    t = np.linspace(0, duration_sec, n, endpoint=False)
    sig = 0.25 * np.sin(2 * np.pi * 220.0 * t)
    sec_per_beat = 60.0 / bpm
    for b in range(int(duration_sec / sec_per_beat)):
        idx = int(b * sec_per_beat * sr)
        k_len = min(int(0.12 * sr), n - idx)
        if k_len > 0:
            kt = np.linspace(0, k_len / sr, k_len, endpoint=False)
            sig[idx : idx + k_len] += 0.65 * np.sin(2 * np.pi * 60.0 * kt) * np.exp(-kt * 18.0)
    buf = io.BytesIO()
    sf.write(buf, sig.astype(np.float32), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _auth_headers(client: TestClient) -> dict[str, str]:
    settings = get_settings()
    resp = client.post(
        "/api/auth/login",
        json={"email": settings.owner_email, "password": settings.owner_password},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_auth_protection():
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        # Unauthenticated request must fail
        r_unauth = client.get("/api/projects")
        assert r_unauth.status_code == 401


def test_full_e2e_audio_production_pipeline():
    """E2E: Login -> Create Project -> Upload WAV -> Analyze -> Stems Status -> Generate Beat -> Remix -> Assistant -> Mastering -> Export MP3/WAV -> Download."""
    with TestClient(app) as client:
        headers = _auth_headers(client)

        # 1. Create Project
        p_resp = client.post(
            "/api/projects",
            headers=headers,
            json={"name": "E2E Vinahouse Club", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
        )
        assert p_resp.status_code == 201
        project_id = p_resp.json()["id"]

        # 2. Upload real WAV
        wav_bytes = _make_test_wav_bytes(duration_sec=5.0, bpm=140.0)
        up_resp = client.post(
            "/api/tracks/upload",
            headers=headers,
            data={"project_id": project_id, "title": "Test Kick Loop"},
            files={"file": ("test_loop.wav", wav_bytes, "audio/wav")},
        )
        assert up_resp.status_code == 201
        track = up_resp.json()
        assert track["duration_seconds"] > 4.5
        assert track["sample_rate"] == 44100
        assert len(track["waveform_peaks"]) > 10
        track_id = track["id"]

        # 3. AI Music Analysis
        an_resp = client.post(f"/api/analysis/analyze/{track_id}", headers=headers)
        assert an_resp.status_code == 200
        an = an_resp.json()
        assert an["bpm"] > 0
        assert an["musical_key"]
        assert len(an["segments"]) >= 4

        # 4. Stem Separation honest status (PENDING_CONFIGURATION without GPU worker)
        st_resp = client.post(f"/api/stems/separate/{track_id}", headers=headers)
        assert st_resp.status_code == 200
        assert st_resp.json()["status"] in {"PENDING_CONFIGURATION", "COMPLETED"}

        # 5. Beat Library
        lib_resp = client.get("/api/library?genre=vinahouse", headers=headers)
        assert lib_resp.status_code == 200
        assert len(lib_resp.json()["items"]) >= 1

        # 6. AI Music Generator (Real MIDI + WAV)
        gen_resp = client.post(
            "/api/generator/generate",
            headers=headers,
            json={"project_id": project_id, "name": "Test Beat", "gen_type": "full_beat", "genre": "vinahouse", "bpm": 140.0, "musical_key": "Am", "bars": 2},
        )
        assert gen_resp.status_code == 201
        gen = gen_resp.json()
        assert gen["midi_notes"] > 0
        assert gen["duration_seconds"] > 1.0

        # 7. AI Remix Producer (Real rendered WAV)
        rm_resp = client.post(
            "/api/remix/create",
            headers=headers,
            json={
                "project_id": project_id,
                "source_track_id": track_id,
                "name": "Vinahouse Club Mix",
                "genre": "vinahouse",
                "bpm": 140.0,
                "musical_key": "Am",
                "target_duration_seconds": 8.0,
                "vocal_mode": "keep_vocal",
                "melody_mode": "ai_lead",
            },
        )
        assert rm_resp.status_code == 201
        remix = rm_resp.json()
        remix_id = remix["id"]
        assert remix["output_duration_seconds"] >= 7.5
        assert len(remix["sections"]) == 6
        assert len(remix["tracks"]) == 5

        # Stream rendered remix audio & verify non-empty audio bytes
        import httpx
        stream_url = remix["stream_url"]
        if stream_url.startswith("http://localhost:8000"):
            st_audio = client.get(stream_url.replace("http://localhost:8000", ""))
        else:
            st_audio = httpx.get(stream_url, timeout=30.0)
        assert st_audio.status_code == 200
        assert len(st_audio.content) > 10000

        # 8. Vietnamese AI Producer Assistant
        ai_resp = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"project_id": project_id, "prompt": "Tăng BPM lên 142 và giữ nguyên vocal", "auto_execute": True},
        )
        assert ai_resp.status_code == 200
        assert ai_resp.json()["interpretation"]["understood"] is True
        assert ai_resp.json()["executed"]["applied_count"] == 2

        # 9. Mastering
        mas_resp = client.post(
            "/api/mastering/evaluate",
            headers=headers,
            json={"project_id": project_id, "remix_version_id": remix_id, "mode": "auto", "preset": "club_loud"},
        )
        assert mas_resp.status_code == 200
        assert "pre_lufs" in mas_resp.json()["diagnostics"]

        # 10. Smart Export MP3 320kbps & Download
        exp_resp = client.post(
            "/api/export",
            headers=headers,
            json={
                "project_id": project_id,
                "remix_version_id": remix_id,
                "format": "mp3",
                "quality": "320kbps",
                "sample_rate": 44100,
                "normalize": True,
            },
        )
        assert exp_resp.status_code == 201
        exp = exp_resp.json()
        assert exp["file_size_bytes"] > 10000
        dl_url = exp["download_url"]
        if dl_url.startswith("http://localhost:8000"):
            dl_resp = client.get(dl_url.replace("http://localhost:8000", ""))
        else:
            dl_resp = httpx.get(dl_url, timeout=30.0)
        assert dl_resp.status_code == 200
        assert len(dl_resp.content) == exp["file_size_bytes"]

        # 11. Async Multi-Track Render Engine (POST /api/editor/render + Job Polling)
        import time
        ed_resp = client.post(
            "/api/editor/render",
            headers=headers,
            json={
                "project_id": project_id,
                "output_format": "wav",
                "tracks": [
                    {
                        "track_id": "t1",
                        "name": "Clip 1",
                        "volume": 0.9,
                        "pan": -0.2,
                        "muted": False,
                        "solo": False,
                        "fade_in": 0.2,
                        "fade_out": 0.2,
                        "clips": [
                            {
                                "id": "c1",
                                "label": "Remix Cut",
                                "source_type": "remix_version",
                                "source_id": remix_id,
                                "clip_start": 0.0,
                                "clip_end": 2.0,
                                "timeline_position": 0.0,
                                "duration": 2.0,
                            }
                        ],
                    },
                    {
                        "track_id": "t2",
                        "name": "Clip 2",
                        "volume": 0.8,
                        "pan": 0.2,
                        "muted": False,
                        "solo": False,
                        "fade_in": 0.1,
                        "fade_out": 0.1,
                        "clips": [
                            {
                                "id": "c2",
                                "label": "Source Overlay",
                                "source_type": "source_track",
                                "source_id": track_id,
                                "clip_start": 0.0,
                                "clip_end": 2.0,
                                "timeline_position": 1.0,
                                "duration": 2.0,
                            }
                        ],
                    },
                ],
            },
        )
        assert ed_resp.status_code == 202
        job_id = ed_resp.json()["job_id"]
        job_data = None
        for _ in range(30):
            jr = client.get(f"/api/system/jobs/{job_id}", headers=headers)
            assert jr.status_code == 200
            job_data = jr.json()
            if job_data["status"] in {"completed", "failed"}:
                break
            time.sleep(0.3)
        assert job_data is not None
        assert job_data["status"] == "completed", job_data.get("error_message")
        assert job_data["result"]["duration_seconds"] >= 2.8
        assert job_data["result"]["file_size_bytes"] > 10000

        # 12. Vocal Stem Integration in Remix Producer
        from app.core.database import SessionLocal
        from app.models.entities import Stem
        from app.services.storage import StorageService
        storage = StorageService()
        stem_key = f"projects/{project_id}/stems/{track_id}_vocal.wav"
        storage.save_bytes(stem_key, _make_test_wav_bytes(duration_sec=4.0, bpm=140.0), "audio/wav")
        with SessionLocal() as db:
            db.add(
                Stem(
                    track_id=track_id,
                    stem_type="vocal",
                    storage_key=stem_key,
                    file_size_bytes=1000,
                    duration_seconds=4.0,
                    provider="test_cloud_demucs",
                    status="completed",
                )
            )
            db.commit()

        rm_stem_resp = client.post(
            "/api/remix/create",
            headers=headers,
            json={
                "project_id": project_id,
                "source_track_id": track_id,
                "name": "Clean Vocal Stem Remix",
                "genre": "vinahouse",
                "bpm": 140.0,
                "musical_key": "Am",
                "target_duration_seconds": 8.0,
                "vocal_mode": "keep_vocal",
                "melody_mode": "ai_lead",
            },
        )
        assert rm_stem_resp.status_code == 201
        assert rm_stem_resp.json()["output_duration_seconds"] >= 7.5

        # 13. 1-Click Auto-Remix, Reference Remix Learning & Compatible Mix Finder
        auto_resp = client.post(
            "/api/remix/auto-remix",
            headers=headers,
            json={"project_id": project_id, "source_track_id": track_id},
        )
        assert auto_resp.status_code == 201
        assert auto_resp.json()["output_duration_seconds"] >= 7.5

        learn_resp = client.post(
            "/api/remix/learn-reference",
            headers=headers,
            json={"project_id": project_id, "track_id": track_id, "profile_name": "Test Reference DNA"},
        )
        assert learn_resp.status_code == 201
        prof_id = learn_resp.json()["id"]

        apply_resp = client.post(
            "/api/remix/apply-reference",
            headers=headers,
            json={"project_id": project_id, "target_track_id": track_id, "reference_profile_id": prof_id},
        )
        assert apply_resp.status_code == 201
        assert apply_resp.json()["output_duration_seconds"] >= 7.5

        compat_resp = client.post(
            "/api/tracks/find-compatible",
            headers=headers,
            json={"bpm": 140.0, "musical_key": "Am", "query": ""},
        )
        assert compat_resp.status_code == 200
        assert compat_resp.json()["target_camelot"] == "8A"
