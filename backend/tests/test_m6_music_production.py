"""Milestone M6 Tests: MIDI Generation, Arrangement, Sample Library, Mastering, Export & AI Producer."""

from __future__ import annotations

import io
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.main import app
from app.models.entities import AudioJob, ExportFile, Project, RemixVersion
from app.services.audio_engine import generate_midi_and_audio, run_ffmpeg_master_and_export
from app.workers.queue import claim_next_job, process_claimed_job

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_m6_midi_reproducibility_and_time_signature(tmp_path: Path):
    wav1 = tmp_path / "m1.wav"
    mid1 = tmp_path / "m1.mid"
    wav2 = tmp_path / "m2.wav"
    mid2 = tmp_path / "m2.mid"

    res1 = generate_midi_and_audio(
        out_wav=wav1,
        out_mid=mid1,
        gen_type="full_beat",
        genre="vinahouse",
        bpm=140.0,
        musical_key="Am",
        bars=2,
        render_audio=True,
        seed=777,
        swing=0.2,
        velocity=110,
        quantize="1/16",
        time_signature="4/4",
        include_percussion=True,
    )
    res2 = generate_midi_and_audio(
        out_wav=wav2,
        out_mid=mid2,
        gen_type="full_beat",
        genre="vinahouse",
        bpm=140.0,
        musical_key="Am",
        bars=2,
        render_audio=True,
        seed=777,
        swing=0.2,
        velocity=110,
        quantize="1/16",
        time_signature="4/4",
        include_percussion=True,
    )

    assert mid1.read_bytes()[:4] == b"MThd"
    assert mid1.read_bytes() == mid2.read_bytes()
    assert res1["seed_used"] == 777
    assert res1["time_signature"] == "4/4"
    assert wav1.exists() and wav1.stat().st_size > 1000


def test_m6_generator_api_and_arrangement_non_destructive():
    headers = _auth_headers()
    proj_res = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "M6 Producer Test", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    gen_res = client.post(
        "/api/generator/generate",
        headers=headers,
        json={
            "project_id": project_id,
            "name": "M6 Seeded Beat",
            "gen_type": "drum_pattern",
            "genre": "vinahouse",
            "bpm": 140.0,
            "musical_key": "Am",
            "bars": 2,
            "render_audio": True,
            "seed": 123,
            "swing": 0.15,
            "velocity": 108,
            "quantize": "1/16",
            "time_signature": "3/4",
        },
    )
    assert gen_res.status_code == 201
    g_data = gen_res.json()
    assert g_data["seed"] == 123
    assert g_data["time_signature"] == "3/4"
    assert g_data["midi_url"]

    tpl_res = client.get("/api/remix/arrangement-templates", headers=headers)
    assert tpl_res.status_code == 200
    assert "vinahouse" in tpl_res.json()["templates"]

    remix_res = client.post(
        "/api/remix/create",
        headers=headers,
        json={
            "project_id": project_id,
            "name": "M6 Base Remix",
            "genre": "vinahouse",
            "bpm": 140.0,
            "musical_key": "Am",
            "target_duration_seconds": 8.0,
        },
    )
    assert remix_res.status_code == 201
    remix_id = remix_res.json()["id"]

    arr_res = client.put(
        f"/api/remix/{remix_id}/arrangement",
        headers=headers,
        json={
            "sections": [
                {"section_type": "Intro", "bars": 4, "energy": 0.4},
                {"section_type": "Drop", "bars": 8, "energy": 0.98},
            ],
            "create_new_version": True,
            "new_version_name": "M6 Arr Branch",
        },
    )
    assert arr_res.status_code == 200
    assert arr_res.json()["id"] != remix_id
    assert len(arr_res.json()["sections"]) == 2

    client.delete(f"/api/projects/{project_id}", headers=headers)


def test_m6_library_search_favorite_and_upload(tmp_path: Path):
    headers = _auth_headers()
    list_res = client.get("/api/library?q=Vinahouse", headers=headers)
    assert list_res.status_code == 200
    items = list_res.json()["items"]
    assert len(items) >= 1
    first_id = items[0]["id"]

    fav_res = client.post(f"/api/library/{first_id}/favorite", headers=headers)
    assert fav_res.status_code == 200
    is_fav = fav_res.json()["is_favorite"]

    # Toggle back to clean state
    fav_res2 = client.post(f"/api/library/{first_id}/favorite", headers=headers)
    assert fav_res2.status_code == 200
    assert fav_res2.json()["is_favorite"] is (not is_fav)

    # Create tiny valid WAV for upload
    wav_path = tmp_path / "sample_up.wav"
    mid_path = tmp_path / "sample_up.mid"
    generate_midi_and_audio(wav_path, mid_path, "drum_pattern", "vinahouse", 140.0, "Am", bars=1, render_audio=True)

    up_res = client.post(
        "/api/library/upload",
        headers=headers,
        files={"file": ("my_kick.wav", wav_path.read_bytes(), "audio/wav")},
        data={"name": "M6 Custom Kick", "category": "Kick", "genre": "vinahouse", "bpm": "140", "license_spdx": "CC0-1.0"},
    )
    assert up_res.status_code == 201
    assert up_res.json()["license"]["spdx_id"] == "CC0-1.0"
    assert up_res.json()["stream_url"]

    del_res = client.delete(f"/api/library/{up_res.json()['id']}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True


def test_m6_mastering_flac_mono_and_async_worker_export(tmp_path: Path):
    headers = _auth_headers()
    in_wav = tmp_path / "src.wav"
    in_mid = tmp_path / "src.mid"
    generate_midi_and_audio(in_wav, in_mid, "full_beat", "vinahouse", 140.0, "Am", bars=2, render_audio=True)

    out_flac = tmp_path / "master.flac"
    meta = run_ffmpeg_master_and_export(
        input_path=in_wav,
        output_path=out_flac,
        out_format="flac",
        quality="lossless",
        sample_rate=44100,
        normalize=True,
        channels="mono",
        mastering_preset="streaming",
        bypass_mastering=False,
    )
    assert out_flac.exists()
    assert out_flac.read_bytes()[:4] == b"fLaC"
    assert meta["channels"] == 1
    assert "peak_dbfs" in meta and "rms_dbfs" in meta and "approx_lufs" in meta

    # Test async export via PostgreSQL job queue + worker
    proj_res = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "M6 Async Export", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
    )
    project_id = proj_res.json()["id"]
    remix_res = client.post(
        "/api/remix/create",
        headers=headers,
        json={"project_id": project_id, "name": "M6 Export Source", "genre": "vinahouse", "bpm": 140.0, "target_duration_seconds": 8.0},
    )
    remix_id = remix_res.json()["id"]

    async_res = client.post(
        "/api/export/async",
        headers=headers,
        json={
            "project_id": project_id,
            "remix_version_id": remix_id,
            "format": "flac",
            "quality": "lossless",
            "sample_rate": 44100,
            "channels": "stereo",
            "normalize": True,
            "mastering_preset": "club",
        },
    )
    assert async_res.status_code == 202
    job_id = async_res.json()["job_id"]

    db = SessionLocal()
    try:
        job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
        assert job is not None
        process_claimed_job(db, job, "test-worker-m6", get_settings())
        db.refresh(job)
        assert job.status == "completed"
        assert job.result["format"] == "flac"
        assert db.query(ExportFile).filter(ExportFile.id == job.result["export_id"]).count() == 1
    finally:
        db.close()

    client.delete(f"/api/projects/{project_id}", headers=headers)


def test_m6_assistant_context_and_expanded_actions():
    headers = _auth_headers()
    proj_res = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "M6 AI Context", "genre": "vinahouse", "target_bpm": 135.0, "target_key": "Am"},
    )
    project_id = proj_res.json()["id"]

    chat_res = client.post(
        "/api/assistant/chat",
        headers=headers,
        json={"project_id": project_id, "prompt": "Đổi key sang Gm và áp dụng mastering chuẩn streaming", "auto_execute": True},
    )
    assert chat_res.status_code == 200
    interp = chat_res.json()["interpretation"]
    assert interp["understood"] is True
    action_types = {a["type"] for a in interp["actions"]}
    assert "update_key" in action_types
    assert "apply_mix_preset" in action_types

    # Export action requires confirmation
    exp_chat = client.post(
        "/api/assistant/chat",
        headers=headers,
        json={"project_id": project_id, "prompt": "Xuất file flac", "auto_execute": True},
    )
    assert exp_chat.status_code == 200
    assert exp_chat.json()["interpretation"]["requires_confirmation"] is True

    # Autonomous AI Compose (LMMS + MuseScore) without source track
    comp_res = client.post(
        "/api/remix/ai-compose",
        headers=headers,
        json={"project_id": project_id, "genre": "vinahouse", "bpm": 140.0, "musical_key": "Am", "target_duration_seconds": 8.0},
    )
    assert comp_res.status_code == 201
    comp_d = comp_res.json()
    assert comp_d["output_duration_seconds"] >= 7.5
    assert comp_d["stream_url"]
    assert comp_d["musicxml_url"]

    # AI Punchy Heavy Bass endpoint (808 / Vinahouse / Square Sub)
    bass_res = client.post(
        "/api/generator/punchy-bass",
        headers=headers,
        json={
            "project_id": project_id,
            "name": "M6 Punchy 808",
            "bpm": 140.0,
            "musical_key": "Am",
            "bars": 2,
            "bass_style": "808_sub",
            "drive": 2.8,
            "sub_level": 0.9,
        },
    )
    assert bass_res.status_code == 201
    bd = bass_res.json()
    assert bd["stream_url"] and bd["midi_url"]
    assert bd["bass_style"] == "808_sub"

    client.delete(f"/api/projects/{project_id}", headers=headers)
