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
