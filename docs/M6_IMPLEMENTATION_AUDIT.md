# M6 Implementation Audit — AI Remix Producer & Music Production Engine

**Date:** 2026-12-03  
**Base Commit:** `f68c8b1` (M5 accepted)  
**Branch:** `main`  

---

## 1. Executive Summary

Before implementing **Milestone M6**, we audited the existing M1–M5 codebase across backend (`FastAPI`, `SQLAlchemy`, `Alembic`, `audio_engine.py`, `assistant.py`, `workers/queue.py`), frontend (`Next.js`, `MultiTrackEditor.tsx`, `studio/[id]/page.tsx`), database (`Supabase PostgreSQL`), and object storage (`Backblaze B2`).

---

## 2. Module Status Matrix

| Module | Status | Current Implementation | M6 Gap / Action Needed |
|---|---|---|---|
| **AI Assistant (Gemini)** | `PARTIAL` | `backend/app/services/assistant.py` calls Gemini REST API with `x-goog-api-key`, retry, Vietnamese parser fallback, and `ALLOWED_ACTIONS`. Persisted in `AssistantMessage` table. | Needs richer project context (tracks, BPM/Key analysis, active jobs) passed to Gemini, plus expanded `ALLOWED_ACTIONS` (`update_key`, `generate_midi`, `apply_mix_preset`, `export_project`) with confirmation flags. |
| **Arrangement Engine** | `PARTIAL` | `RemixVersion.arrangement_json` + `render_remix_audio()` in `audio_engine.py` + `GET/POST /api/remix/project/{id}`. | Needs non-destructive `PUT /api/remix/{remix_id}/arrangement` endpoint for editing sections/bars/energy and genre arrangement templates endpoint. |
| **Beat & MIDI Generation** | `PARTIAL` | `generate_midi_and_audio()` in `audio_engine.py` uses `mido` to generate real `.mid` + `.wav` (`kick`, `snare`, `hihat`, `bass`, `chords`, `lead`), stored in `SampleAsset`. | Needs `seed`, `swing`, `velocity`, `quantize`, `time_signature`, `open_hihat`/`clap`/`percussion` layers, reproducible parameter persistence in `SampleAsset.midi_data`, and dedicated `.mid` download endpoint. |
| **Sample Library** | `PARTIAL` | `backend/app/api/library.py` has 14 seeded `BeatLibraryItem` entries with `AssetLicense`, filters by category/genre/key/mood/BPM/energy. | Needs keyword search (`q`), favorites toggle (`POST /api/library/{id}/favorite`), and legal user sample upload (`POST /api/library/upload` to B2 with magic-bytes & license metadata). |
| **Multi-track Production** | `PARTIAL` | `MultiTrackEditor.tsx` + `backend/app/api/tracks.py` + `render_multitrack_timeline()` support clips, trim, split, fade, gain, mute/solo, pan, undo/redo. | Needs Snap-to-Grid toggle (1/4, 1/8, 1/16), autosave status/hook, and per-track EQ/FX controls wired to studio state. |
| **Mixing & Mastering Engine** | `PARTIAL` | `audio_engine.py` has EQ (`low/mid/high`), LPF/HPF, reverb, delay, limiter, and `run_ffmpeg_master_and_export()` with Peak/RMS/LUFS measurement. | Needs Mastering Presets (`streaming`, `club`, `dj_mix`, `hq_wav`), Bypass/Reset, A/B preview support, and real-time Peak/RMS/LUFS/clipping meters surfaced clearly in UI. |
| **Export Engine** | `PARTIAL` | `backend/app/api/export.py` supports synchronous WAV & MP3 (`192k`/`320k`) export + B2 upload + `StorageQuotaGuard`. | Needs **FLAC** export, `stereo`/`mono` channel mode, async background export (`POST /api/export/async` -> PostgreSQL `AudioJob` -> Worker `export` handler), idempotency, and strict no-`ExportFile`-on-failure guarantee. |
| **Storage & Job Queue** | `COMPLETED` | Backblaze B2 (`StorageService`), `StorageQuotaGuard`, and PostgreSQL `AudioJob` queue (`workers/queue.py`) are production-ready. | Reuse directly for sample uploads and async exports. |
| **Audio Analysis & Stems** | `COMPLETED` | M5 `AudioAnalysis`, `BeatMap`, `SongStructureSegment`, and `CloudStemAdapter` are complete and tested. | Feed analysis BPM/Key/Structure directly into M6 AI Producer context. |
| **External Cloud Stem GPU** | `BLOCKED` | `CloudStemAdapter` awaits optional external GPU inference URL (`PENDING_CONFIGURATION`). | Not required for M6 core production engine; keep adapter intact. |

---

## 3. Architectural Principles for M6

1. **Zero Regression**: Keep all M1–M5 routes, Alembic migrations (`0004_m5_analysis_stems`), B2 storage keys, and 23 existing tests intact.
2. **Real DSP & MIDI**: Every `.mid` file is generated with `mido` (`MThd` header, real ticks/tempo/time-signature/velocities); every `.wav`/`.mp3`/`.flac` export is processed with FFmpeg and measured for Peak dBFS, RMS dBFS, and Integrated LUFS.
3. **No Schema Breaking Changes**: Reuse existing `JSONB` columns (`SampleAsset.midi_data`, `RemixVersion.arrangement_json`, `AudioJob.payload_json`, `AppSetting`) so no risky destructive DB migration is required.
