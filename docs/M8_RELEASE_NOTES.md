# AI DJ STUDIO v1.0.0 — M8 Release Notes

**Release Tag:** `v1.0.0-m8`  
**Branch:** `main`  

## Highlights (M1–M8)
- **Cloud Persistence:** Supabase PostgreSQL + Alembic (`0004_m5_analysis_stems`) + Backblaze B2 private storage with `StorageQuotaGuard`.
- **Audio Intelligence & DJ Performance:** Librosa BPM/Key/BeatMap/Structure analysis, multi-zoom waveform, Dual-Deck Web Audio/Tone.js DJ Mixer with BPM Sync, EQ, Filter & FX.
- **AI Remix Producer & Production:** Context-aware Gemini Vietnamese Producer Assistant, non-destructive Arrangement Engine, reproducible `mido` MIDI/Beat generation, Sample Library with upload/favorites, Multi-track editor (Snap-to-Grid, Undo/Redo, Autosave), FFmpeg Mixing/Mastering presets, and WAV/MP3/FLAC Export (sync & async worker).
- **Security, UI/UX & Release Readiness:** Owner-only JWT, login rate limiting, HTTP security headers, `validate_production_config()` startup check, Dockerfiles, `.env.example`, Job Monitoring & Storage Management UI, and full M1–M8 QA test suite.
