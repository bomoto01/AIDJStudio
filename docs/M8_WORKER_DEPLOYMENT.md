# M8 Standalone Worker Deployment Guide

## 1. Entrypoint & Lifecycle
- **Command:** `python -m app.workers.main` (can share the `backend/Dockerfile` image with overridden CMD).
- **Claiming:** Uses PostgreSQL `FOR UPDATE SKIP LOCKED` so multiple workers never claim the same `AudioJob`.
- **Heartbeat & Recovery:** Updates `WorkerHeartbeat` on every loop; `recover_stale_jobs()` re-queues stalled jobs on startup without duplicating `ExportFile` outputs.
- **Graceful Shutdown:** Handles `SIGINT` and `SIGTERM`, marking worker status `stopped` cleanly.

## 2. External GPU Limitation
- CPU-light tasks (`audio_analysis`, `multitrack_render`, `export`) run directly on the worker.
- GPU stem separation (`stem_separation`) checks `CloudStemAdapter.is_configured()`. When `CLOUD_GPU_WORKER_URL` / `HF_API_TOKEN` are unset, jobs fail honestly with `not_configured` instead of faking stems.
