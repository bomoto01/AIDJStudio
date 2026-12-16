"""Vietnamese AI Producer Assistant with Structured Actions & Validation."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import AudioAnalysis, AudioJob, Project, ProjectVersion, RemixVersion, SourceTrack
from app.services.audio_engine import GENRE_PRESETS

ALLOWED_ACTIONS = {
    "update_bpm",
    "update_key",
    "update_genre",
    "set_vocal_mode",
    "add_arrangement_section",
    "boost_bass",
    "add_lead_synth",
    "enhance_drop",
    "create_remix_version",
    "generate_midi",
    "apply_mix_preset",
    "export_project",
}

GENRE_ALIASES = {
    "đập đập": "vinahouse_dap",
    "dap dap": "vinahouse_dap",
    "vinahouse đập": "vinahouse_dap",
    "vinahouse": "vinahouse",
    "việt remix": "viet_remix",
    "viet remix": "viet_remix",
    "edm": "edm",
    "house": "house",
    "deep house": "deep_house",
    "tech house": "tech_house",
    "progressive house": "progressive_house",
    "techno": "techno",
    "trance": "trance",
    "future bass": "future_bass",
}


def _build_project_context(db: Session | None, project: Project) -> str:
    if db is None:
        return f"genre={project.genre}, bpm={project.target_bpm}, key={project.target_key}"
    tracks_cnt = db.query(SourceTrack).filter(SourceTrack.project_id == project.id).count()
    remixes_cnt = db.query(RemixVersion).filter(RemixVersion.project_id == project.id).count()
    jobs_cnt = db.query(AudioJob).filter(AudioJob.project_id == project.id, AudioJob.status.in_(["queued", "running"])).count()
    latest_track = db.query(SourceTrack).filter(SourceTrack.project_id == project.id).order_by(SourceTrack.created_at.desc()).first()
    analysis_str = "chưa phân tích"
    if latest_track:
        ana = db.query(AudioAnalysis).filter(AudioAnalysis.track_id == latest_track.id).first()
        if ana:
            analysis_str = f"track={latest_track.original_filename}, detected_bpm={ana.bpm}, detected_key={ana.musical_key}, duration={latest_track.duration_seconds}s"
        else:
            analysis_str = f"track={latest_track.original_filename}, duration={latest_track.duration_seconds}s"
    return (
        f"genre={project.genre}, target_bpm={project.target_bpm}, target_key={project.target_key}, "
        f"tracks={tracks_cnt}, remixes={remixes_cnt}, active_jobs={jobs_cnt}, analysis=({analysis_str})"
    )


def _call_gemini_structured(prompt: str, project: Project, api_key: str, context_str: str = "") -> dict[str, Any] | None:
    """Call Gemini REST API from backend only using x-goog-api-key header with retry on 429/500/503."""
    proj_ctx = context_str or f"genre={project.genre}, bpm={project.target_bpm}, key={project.target_key}"
    sys_prompt = (
        "Bạn là AI Producer Assistant chuyên nghiệp cho AI DJ STUDIO. "
        "Trả lời bằng JSON hợp lệ gồm `reply` (tiếng Việt, hữu ích, súc tích) và `actions` (mảng). "
        "Nếu người dùng hỏi tư vấn mix nhạc, chọn bài, phối khí hoặc kỹ thuật DJ thì trả lời trực tiếp vào `reply` và để `actions` rỗng `[]`. "
        f"Nếu có lệnh chỉnh sửa dự án, chỉ dùng các action type trong: {sorted(ALLOWED_ACTIONS)}. "
        f"Thể loại hợp lệ: {list(GENRE_PRESETS.keys())}. "
        f"Ngữ cảnh dự án hiện tại: {proj_ctx}."
    )
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    body = {
        "contents": [{"parts": [{"text": f"{sys_prompt}\n\nYêu cầu người dùng: {prompt}"}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }

    for model_name in ("gemini-3.8-flash", "gemini-2.5-flash"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        for attempt in range(2):
            try:
                resp = httpx.post(url, headers=headers, json=body, timeout=8.0)
                if resp.status_code == 404:
                    break
                if resp.status_code in {429, 500, 502, 503, 504}:
                    if attempt == 0:
                        time.sleep(0.3)
                        continue
                    return None
                if resp.status_code != 200:
                    return None

                data = resp.json()
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(raw_text)
                if not isinstance(parsed, dict):
                    return None

                raw_actions = parsed.get("actions")
                if not isinstance(raw_actions, list):
                    raw_actions = []

                valid_actions: list[dict[str, Any]] = []
                for a in raw_actions:
                    if (
                        isinstance(a, dict)
                        and a.get("type") in ALLOWED_ACTIONS
                        and isinstance(a.get("params", {}), dict)
                    ):
                        valid_actions.append({"type": a["type"], "params": a.get("params", {})})

                reply_text = parsed.get("reply")
                if not isinstance(reply_text, str) or not reply_text.strip():
                    reply_text = "Đã phân tích yêu cầu qua Gemini." if valid_actions else ""

                if valid_actions or reply_text:
                    return {
                        "understood": bool(valid_actions),
                        "reply": reply_text or "Không tìm thấy hành động hợp lệ trong yêu cầu.",
                        "actions": valid_actions,
                        "requires_confirmation": any(
                            a["type"] in {"create_remix_version", "update_genre", "export_project"} for a in valid_actions
                        ),
                        "llm_provider": "Gemini 3.8 Flash + Validator" if model_name == "gemini-3.8-flash" else "Gemini 2.5 Flash + Validator",
                    }
                return None
            except (httpx.TimeoutException, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
                if attempt == 0:
                    time.sleep(0.2)
                    continue
                return None
    return None


def interpret_vietnamese_prompt(prompt: str, project: Project, db: Session | None = None) -> dict[str, Any]:
    """Parse Vietnamese producer prompt into validated structured actions."""
    text = prompt.lower().strip()
    actions: list[dict[str, Any]] = []
    explanations: list[str] = []

    # 1. BPM detection: e.g. "tăng bpm lên 140", "bpm 138"
    bpm_match = re.search(r"bpm\s*(?:lên|thanh|thành|=|:)?\s*(\d{2,3})", text)
    if bpm_match:
        bpm = float(bpm_match.group(1))
        if 60.0 <= bpm <= 200.0:
            actions.append({"type": "update_bpm", "params": {"bpm": bpm}})
            explanations.append(f"Đặt BPM mục tiêu thành {int(bpm)}.")

    # 2. Genre switch: e.g. "chuyển sang vinahouse"
    for alias, genre_id in GENRE_ALIASES.items():
        if alias in text:
            actions.append({"type": "update_genre", "params": {"genre": genre_id}})
            explanations.append(f"Chuyển thể loại dự án sang {genre_id}.")
            break

    # 3. Vocal mode
    if "giữ nguyên vocal" in text or "giữ vocal" in text:
        actions.append({"type": "set_vocal_mode", "params": {"vocal_mode": "keep_vocal"}})
        explanations.append("Bật chế độ giữ nguyên Vocal gốc.")
    elif "bỏ vocal" in text or "không vocal" in text or "instrumental" in text:
        actions.append({"type": "set_vocal_mode", "params": {"vocal_mode": "instrumental"}})
        explanations.append("Chuyển sang chế độ Instrumental (tắt Vocal).")

    # 4. Bass boost
    if "bass mạnh" in text or "tăng bass" in text or "boost bass" in text:
        actions.append({"type": "boost_bass", "params": {"gain_db": 3.0}})
        explanations.append("Tăng lực Sub/Bass (+3 dB) trong cấu hình Mixer.")

    # 5. Lead synth
    if "lead synth" in text or "thêm lead" in text or "supersaw" in text:
        actions.append({"type": "add_lead_synth", "params": {"melody_mode": "supersaw"}})
        explanations.append("Thêm lớp Lead Supersaw vào Remix.")

    # 6. Build-up bars: e.g. "tạo build-up 16 bars"
    buildup_match = re.search(r"build[-\s]?up\s*(\d{1,2})\s*(?:bar|bars|nhịp)?", text)
    if buildup_match or "tạo build-up" in text or "build-up" in text:
        bars = int(buildup_match.group(1)) if buildup_match else 16
        bars = max(4, min(32, bars))
        actions.append({
            "type": "add_arrangement_section",
            "params": {"section_type": "Build-up", "bars": bars, "energy": 0.78},
        })
        explanations.append(f"Thêm đoạn Build-up dài {bars} bars vào Arrangement.")

    # 7. Drop mạnh hơn
    if "drop mạnh" in text or "tăng drop" in text:
        actions.append({"type": "enhance_drop", "params": {"energy": 0.95}})
        explanations.append("Nâng năng lượng Drop lên mức tối đa (0.95).")

    # 8. Tạo thêm bản Remix
    if "tạo thêm" in text and "remix" in text or "tạo bản remix" in text:
        actions.append({
            "type": "create_remix_version",
            "params": {"genre": project.genre, "bpm": project.target_bpm},
        })
        explanations.append("Khởi tạo thêm một phiên bản Remix mới.")

    # 9. Key / Tone nhạc: e.g. "đổi key sang Gm", "tone Am"
    key_match = re.search(r"(?:key|tone|tông)\s*(?:sang|thành|=|:)?\s*([a-g][#b]?m?)", text, re.IGNORECASE)
    if key_match:
        k = key_match.group(1).capitalize()
        actions.append({"type": "update_key", "params": {"musical_key": k}})
        explanations.append(f"Chuyển tông nhạc (Key) dự án sang {k}.")

    # 10. MIDI / Beat generation: e.g. "tạo drum pattern", "tạo midi bassline"
    if "drum" in text or "tạo beat" in text or "tạo midi" in text or "bassline" in text:
        g_type = "bassline" if "bassline" in text else ("drum_pattern" if "drum" in text else "full_beat")
        actions.append({"type": "generate_midi", "params": {"gen_type": g_type, "bars": 4}})
        explanations.append(f"Tạo pattern MIDI ({g_type}, 4 bars) theo BPM {int(project.target_bpm)}.")

    # 11. Mastering / Mix preset: e.g. "mastering club", "chuẩn streaming"
    if "master" in text or "preset" in text or "chuẩn club" in text or "streaming" in text:
        preset = "streaming" if "streaming" in text else ("dj_mix" if "dj" in text else "club")
        actions.append({"type": "apply_mix_preset", "params": {"preset": preset}})
        explanations.append(f"Áp dụng cấu hình Mastering preset '{preset}'.")

    # 12. Export: e.g. "xuất file flac", "export wav"
    if "xuất file" in text or "export" in text:
        fmt = "flac" if "flac" in text else ("wav" if "wav" in text else "mp3")
        actions.append({"type": "export_project", "params": {"format": fmt}})
        explanations.append(f"Chuẩn bị xuất bản nhạc định dạng {fmt.upper()}.")

    requires_confirmation = any(
        a["type"] in {"create_remix_version", "update_genre", "export_project"} for a in actions
    )
    settings = get_settings()

    if not actions and settings.gemini_api_key:
        ctx_str = _build_project_context(db, project)
        gem_res = _call_gemini_structured(prompt, project, settings.gemini_api_key, context_str=ctx_str)
        if gem_res is not None:
            return gem_res

    if not actions:
        return {
            "understood": False,
            "reply": (
                "Tôi chưa nhận diện được lệnh sản xuất cụ thể. "
                "Bạn có thể thử: 'Tăng BPM lên 140', 'Chuyển sang Vinahouse', "
                "'Giữ nguyên vocal', 'Tạo bass mạnh hơn', 'Thêm lead synth', 'Tạo build-up 16 bars'."
            ),
            "actions": [],
            "requires_confirmation": False,
            "llm_provider": "Gemini Free" if settings.gemini_api_key else "Deterministic Vietnamese Action Parser",
        }

    return {
        "understood": True,
        "reply": "Đã phân tích yêu cầu thành công:\n- " + "\n- ".join(explanations),
        "actions": actions,
        "requires_confirmation": requires_confirmation,
        "llm_provider": "Gemini Free + Validator" if settings.gemini_api_key else "Deterministic Vietnamese Action Parser",
    }


def validate_and_execute_actions(
    db: Session,
    project: Project,
    actions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate structured actions strictly against allowlist and apply safely to DB."""
    applied: list[dict[str, Any]] = []
    editor_state = dict(project.editor_state or {})
    mixer_state = dict(project.mixer_state or {})

    for act in actions:
        act_type = act.get("type")
        params = act.get("params") or {}
        if act_type not in ALLOWED_ACTIONS:
            raise ValueError(f"Hành động không được phép: {act_type}")

        elif act_type == "update_bpm":
            bpm = float(params["bpm"])
            if not (60.0 <= bpm <= 200.0):
                raise ValueError("BPM phải nằm trong khoảng 60 - 200.")
            project.target_bpm = bpm
            applied.append(act)

        elif act_type == "update_key":
            m_key = str(params.get("musical_key", "Am")).strip()[:16]
            project.target_key = m_key
            applied.append(act)

        elif act_type == "update_genre":
            genre = str(params["genre"])
            if genre not in GENRE_PRESETS:
                raise ValueError(f"Thể loại không hợp lệ: {genre}")
            project.genre = genre
            applied.append(act)

        elif act_type == "set_vocal_mode":
            mode = str(params.get("vocal_mode", "keep_vocal"))
            editor_state["vocal_mode"] = mode
            applied.append(act)

        elif act_type == "boost_bass":
            gain_db = float(params.get("gain_db", 3.0))
            mixer_state["bass_boost_db"] = max(-6.0, min(9.0, gain_db))
            applied.append(act)

        elif act_type == "add_lead_synth":
            editor_state["melody_mode"] = str(params.get("melody_mode", "supersaw"))
            applied.append(act)

        elif act_type == "add_arrangement_section":
            sections = list(editor_state.get("arrangement_template") or [])
            sections.append({
                "section_type": str(params.get("section_type", "Build-up")),
                "bars": int(params.get("bars", 16)),
                "energy": float(params.get("energy", 0.78)),
            })
            editor_state["arrangement_template"] = sections
            applied.append(act)

        elif act_type == "enhance_drop":
            editor_state["drop_energy"] = float(params.get("energy", 0.95))
            applied.append(act)

        elif act_type == "create_remix_version":
            count = db.query(RemixVersion).filter(RemixVersion.project_id == project.id).count()
            rv = RemixVersion(
                project_id=project.id,
                name=f"{project.genre.upper()} AI Remix #{count + 1}",
                genre=str(params.get("genre", project.genre)),
                bpm=float(params.get("bpm", project.target_bpm)),
                musical_key=project.target_key,
                energy=float(editor_state.get("drop_energy", 0.88)),
                vocal_mode=str(editor_state.get("vocal_mode", "keep_vocal")),
                melody_mode=str(editor_state.get("melody_mode", "ai_lead")),
            )
            db.add(rv)
            applied.append(act)

        elif act_type == "generate_midi":
            editor_state["last_midi_request"] = {
                "gen_type": str(params.get("gen_type", "full_beat")),
                "bars": max(1, min(16, int(params.get("bars", 4)))),
                "bpm": project.target_bpm,
                "musical_key": project.target_key,
            }
            applied.append(act)

        elif act_type == "apply_mix_preset":
            preset_name = str(params.get("preset", "club"))
            preset_map = {
                "streaming": {"target_lufs": -14.0, "eq_low_db": 0.5, "eq_mid_db": 0.0, "eq_high_db": 0.5},
                "club": {"target_lufs": -8.5, "eq_low_db": 2.0, "eq_mid_db": 0.0, "eq_high_db": 1.2},
                "dj_mix": {"target_lufs": -10.5, "eq_low_db": 1.2, "eq_mid_db": -0.5, "eq_high_db": 1.0},
                "hq_wav": {"target_lufs": -11.0, "eq_low_db": 0.0, "eq_mid_db": 0.0, "eq_high_db": 0.0},
            }
            chosen = preset_map.get(preset_name, preset_map["club"])
            mixer_state["mastering_preset"] = preset_name
            mixer_state.update(chosen)
            applied.append(act)

        elif act_type == "export_project":
            editor_state["pending_export"] = {
                "format": str(params.get("format", "mp3")),
            }
            applied.append(act)

    project.editor_state = editor_state
    project.mixer_state = mixer_state

    # Save version snapshot for rollback
    last_ver = (
        db.query(ProjectVersion)
        .filter(ProjectVersion.project_id == project.id)
        .order_by(ProjectVersion.version_number.desc())
        .first()
    )
    next_num = (last_ver.version_number + 1) if last_ver else 1
    db.add(
        ProjectVersion(
            project_id=project.id,
            version_number=next_num,
            label=f"AI Assistant ({len(applied)} actions)",
            snapshot={
                "target_bpm": project.target_bpm,
                "genre": project.genre,
                "target_key": project.target_key,
                "editor_state": editor_state,
                "mixer_state": mixer_state,
            },
        )
    )
    db.commit()
    db.refresh(project)
    return {"applied_count": len(applied), "applied": applied}
