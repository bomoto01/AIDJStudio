"""Milestone M7 Tests: Security Hardening, Ownership, Rate Limiting, Jobs & Storage Management."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.auth import _FAILED_LOGIN_ATTEMPTS
from app.core.config import get_settings
from app.main import app

client = TestClient(app)


def _auth_headers() -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_m7_security_headers_and_login_rate_limit():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    _FAILED_LOGIN_ATTEMPTS.clear()
    for _ in range(10):
        bad = client.post("/api/auth/login", json={"email": "bad@example.com", "password": "wrong"})
        assert bad.status_code == 401

    limited = client.post("/api/auth/login", json={"email": "bad@example.com", "password": "wrong"})
    assert limited.status_code == 429
    _FAILED_LOGIN_ATTEMPTS.clear()


def test_m7_project_ownership_and_storage_bytes():
    headers = _auth_headers()
    create = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "M7 Ownership Check", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
    )
    assert create.status_code == 201
    pid = create.json()["id"]

    listed = client.get("/api/projects", headers=headers)
    assert listed.status_code == 200
    match = [p for p in listed.json()["items"] if p["id"] == pid]
    assert len(match) == 1
    assert "storage_bytes" in match[0]

    # Unauthorized request blocked
    unauth = client.get(f"/api/projects/{pid}")
    assert unauth.status_code == 401

    client.delete(f"/api/projects/{pid}", headers=headers)


def test_m7_jobs_list_and_storage_management():
    headers = _auth_headers()

    jobs_res = client.get("/api/jobs?status=all&limit=10", headers=headers)
    assert jobs_res.status_code == 200
    assert "items" in jobs_res.json()

    st_res = client.get("/api/storage/files", headers=headers)
    assert st_res.status_code == 200
    data = st_res.json()
    assert "quota" in data and "files" in data

    # Safe temp cleanup should only remove tmp/ files, never active DB files
    s = get_settings()
    tmp_dir = Path(s.local_storage_dir) / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    orphan = tmp_dir / "m7_orphan_test.tmp"
    orphan.write_bytes(b"temp-cache")
    assert orphan.exists()

    clean_res = client.post("/api/storage/cleanup", headers=headers)
    assert clean_res.status_code == 200
    assert clean_res.json()["removed_files"] >= 1
    assert not orphan.exists()
