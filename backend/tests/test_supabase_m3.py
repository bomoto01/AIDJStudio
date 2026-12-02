"""Milestone M3: Supabase PostgreSQL, BigInteger/JSONB, Assistant Persistence, Health & SQLite Compatibility Tests."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, is_sqlite
from app.main import app
from app.models.entities import AssistantConversation, AssistantMessage, Profile, Project, UsageLog


def _auth_headers(client: TestClient) -> dict[str, str]:
    s = get_settings()
    r = client.post("/api/auth/login", json={"email": s.owner_email, "password": s.owner_password})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_database_health_endpoint():
    with TestClient(app) as client:
        r = client.get("/health/database")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["dialect"] in {"postgresql", "sqlite"}


def test_sqlite_compatibility_with_new_models(tmp_path):
    """Verify ORM models (BigInteger, JSONType, AssistantConversation/Message) work on SQLite."""
    db_file = tmp_path / "compat_test.db"
    sq_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=sq_engine)
    tables = set(inspect(sq_engine).get_table_names())
    assert "assistant_conversations" in tables
    assert "assistant_messages" in tables
    assert "worker_heartbeats" in tables
    assert len(tables) == 21
    sq_engine.dispose()


def test_postgresql_types_bigint_jsonb_and_assistant_persistence():
    """Verify BigInteger (>32-bit), JSONB nested data, and paginated Assistant persistence on active DB."""
    with TestClient(app) as client:
        headers = _auth_headers(client)

        # 1. Create Project
        p_resp = client.post(
            "/api/projects",
            headers=headers,
            json={"name": "M3 Persistence Test", "genre": "vinahouse", "target_bpm": 140.0, "target_key": "Am"},
        )
        assert p_resp.status_code == 201
        project_id = p_resp.json()["id"]

        # 2. BigInteger (> 2.14GB) + JSONB persistence check
        large_bytes = 5_000_000_000  # 5 GB > 32-bit int max
        with SessionLocal() as db:
            log = UsageLog(
                action="m3.bigint_test",
                resource_type="storage",
                bytes_delta=large_bytes,
                meta={"nested": {"arr": [1, 2, 3], "null_val": None}},
            )
            db.add(log)
            db.commit()
            db.refresh(log)
            assert log.bytes_delta == large_bytes
            assert log.meta["nested"]["arr"] == [1, 2, 3]
            assert log.meta["nested"]["null_val"] is None
            db.delete(log)
            db.commit()

        # 3. AI Assistant conversation & message persistence + pagination
        c1 = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"project_id": project_id, "prompt": "Tăng BPM lên 138", "auto_execute": False},
        )
        assert c1.status_code == 200
        assert c1.json()["conversation_id"] is not None

        c2 = client.post(
            "/api/assistant/chat",
            headers=headers,
            json={"project_id": project_id, "prompt": "Giữ nguyên vocal", "auto_execute": False},
        )
        assert c2.status_code == 200
        assert c2.json()["conversation_id"] == c1.json()["conversation_id"]

        # Retrieve full history
        h_all = client.get(f"/api/assistant/history/{project_id}?limit=10&offset=0", headers=headers)
        assert h_all.status_code == 200
        assert h_all.json()["total"] == 4
        assert len(h_all.json()["items"]) == 4
        assert h_all.json()["items"][0]["role"] == "user"
        assert h_all.json()["items"][1]["role"] == "assistant"
        assert len(h_all.json()["items"][1]["structured_actions"]) >= 1

        # Pagination check
        h_page = client.get(f"/api/assistant/history/{project_id}?limit=2&offset=2", headers=headers)
        assert h_page.status_code == 200
        assert len(h_page.json()["items"]) == 2

        # Invalid project ID -> 404
        h_404 = client.get("/api/assistant/history/nonexistent-project-id", headers=headers)
        assert h_404.status_code == 404

        # Cleanup test project (cascades to assistant_conversations & assistant_messages)
        del_resp = client.delete(f"/api/projects/{project_id}", headers=headers)
        assert del_resp.status_code == 200
