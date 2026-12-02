"""Unit & Integration Tests for Gemini API Assistant Security, Validation, Retry & Fallback."""

import json
import httpx
import pytest

from app.core.config import Settings
from app.models.entities import Project
from app.services import assistant as ast_mod


def _dummy_project() -> Project:
    return Project(
        id="p-test",
        owner_id="owner-1",
        name="Gemini Test",
        genre="vinahouse",
        target_bpm=140.0,
        target_key="Am",
    )


def test_gemini_returns_valid_action(monkeypatch):
    monkeypatch.setattr(ast_mod, "get_settings", lambda: Settings(GEMINI_API_KEY="fake-secret-key"))

    def fake_post(url, headers=None, json=None, timeout=None):
        assert headers["x-goog-api-key"] == "fake-secret-key"
        assert "fake-secret-key" not in url
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"reply": "Đã hiểu, tạo build-up 8 bars.", "actions": [{"type": "add_arrangement_section", "params": {"section_type": "Build-up", "bars": 8, "energy": 0.8}}]}'
                                }
                            ]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    res = ast_mod.interpret_vietnamese_prompt("Làm đoạn dồn lên cao trào nhé", _dummy_project())
    assert res["understood"] is True
    assert res["llm_provider"] == "Gemini 3.8 Flash + Validator"
    assert len(res["actions"]) == 1
    assert res["actions"][0]["type"] == "add_arrangement_section"


def test_gemini_malformed_json_falls_back_safely(monkeypatch):
    monkeypatch.setattr(ast_mod, "get_settings", lambda: Settings(GEMINI_API_KEY="fake-secret-key"))
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "{broken-json"}]}}]},
        ),
    )
    res = ast_mod.interpret_vietnamese_prompt("Yêu cầu mơ hồ chưa rõ", _dummy_project())
    assert res["understood"] is False
    assert res["actions"] == []
    assert "fake-secret-key" not in json.dumps(res)


def test_gemini_disallowed_action_is_stripped_and_blocked(monkeypatch):
    monkeypatch.setattr(ast_mod, "get_settings", lambda: Settings(GEMINI_API_KEY="fake-secret-key"))
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"reply": "Xóa DB", "actions": [{"type": "drop_database", "params": {}}]}'
                                }
                            ]
                        }
                    }
                ]
            },
        ),
    )
    res = ast_mod.interpret_vietnamese_prompt("Hãy xóa hết dữ liệu", _dummy_project())
    assert res["understood"] is False
    assert res["actions"] == []

    # Direct execution of disallowed action must raise ValueError
    with pytest.raises(ValueError):
        ast_mod.validate_and_execute_actions(None, _dummy_project(), [{"type": "drop_database", "params": {}}])


def test_gemini_key_not_configured_uses_deterministic(monkeypatch):
    monkeypatch.setattr(ast_mod, "get_settings", lambda: Settings(GEMINI_API_KEY=""))

    def should_not_call(*args, **kwargs):
        raise AssertionError("Gemini HTTP API must not be called when key is missing")

    monkeypatch.setattr(httpx, "post", should_not_call)
    res = ast_mod.interpret_vietnamese_prompt("Tăng BPM lên 142", _dummy_project())
    assert res["understood"] is True
    assert res["actions"][0]["params"]["bpm"] == 142.0


@pytest.mark.parametrize("status_code", [429, 500, 503])
def test_gemini_http_overload_retries_and_falls_back(monkeypatch, status_code):
    monkeypatch.setattr(ast_mod, "get_settings", lambda: Settings(GEMINI_API_KEY="fake-secret-key"))
    calls = {"count": 0}

    def fake_overload(*args, **kwargs):
        calls["count"] += 1
        return httpx.Response(status_code, json={"error": {"message": "overloaded"}})

    monkeypatch.setattr(httpx, "post", fake_overload)
    res = ast_mod.interpret_vietnamese_prompt("Yêu cầu chưa rõ", _dummy_project())
    assert calls["count"] == 2
    assert res["understood"] is False
    assert "fake-secret-key" not in json.dumps(res)


def test_gemini_timeout_retries_and_falls_back(monkeypatch):
    monkeypatch.setattr(ast_mod, "get_settings", lambda: Settings(GEMINI_API_KEY="fake-secret-key"))
    calls = {"count": 0}

    def fake_timeout(*args, **kwargs):
        calls["count"] += 1
        raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(httpx, "post", fake_timeout)
    res = ast_mod.interpret_vietnamese_prompt("Yêu cầu chưa rõ", _dummy_project())
    assert calls["count"] == 2
    assert res["understood"] is False
