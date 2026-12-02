# M6 — AI Remix Producer & Context-Aware Assistant

## 1. Context-Aware AI Producer Assistant
- `backend/app/services/assistant.py` builds a live project context summary (`_build_project_context`) before calling Gemini:
  - Project genre, target BPM, target Key
  - Source track count, Remix version count, active job count
  - Latest `AudioAnalysis` (detected BPM, detected Key, duration)
- Vietnamese commands are parsed deterministically or via Gemini (`gemini-3.8-flash`) into strict allowlisted actions (`ALLOWED_ACTIONS`).

## 2. Expanded `ALLOWED_ACTIONS`
- `update_bpm`, `update_key`, `update_genre`, `set_vocal_mode`
- `add_arrangement_section`, `enhance_drop`, `create_remix_version`
- `boost_bass`, `add_lead_synth`
- `generate_midi` (drum/bassline/full_beat pattern generation)
- `apply_mix_preset` (`streaming`, `club`, `dj_mix`, `hq_wav`)
- `export_project` (requires explicit user confirmation before execution)

## 3. Version Snapshots & Rollback
Every executed action set creates a `ProjectVersion` snapshot in Supabase PostgreSQL.
