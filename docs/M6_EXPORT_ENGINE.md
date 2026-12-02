# M6 — Export Engine & Sample Library

## 1. Export Formats & Channels
- `POST /api/export` (sync) and `POST /api/export/async` (async via PostgreSQL `AudioJob` + standalone worker).
- Formats: **WAV** (`16bit` / `24bit` PCM), **MP3** (`320kbps` / `192kbps` via `libmp3lame`), **FLAC** (`lossless` via `flac`).
- Channel modes: `stereo` (`-ac 2`) and `mono` (`-ac 1`).
- Worker handler `job_type == "export"` in `backend/app/workers/queue.py` enforces idempotency (`export_job:{job.id}`), checks `StorageQuotaGuard`, uploads to Backblaze B2, and creates `ExportFile` only after all steps succeed.

## 2. Sample Library (`backend/app/api/library.py`)
- Keyword search (`?q=...`), favorites toggle (`POST /api/library/{item_id}/favorite` persisted in `AppSetting`), and legal user sample upload (`POST /api/library/upload` with magic-bytes validation, B2 upload, and `AssetLicense` metadata).
