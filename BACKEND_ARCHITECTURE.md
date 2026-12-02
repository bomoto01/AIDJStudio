# BACKEND ARCHITECTURE — AI DJ STUDIO (M4)

```
backend/app/
  api/          # Request validation, owner-only auth, service calls, serialization
  core/         # config.py, database.py, security.py, exceptions.py, logging.py
  models/       # SQLAlchemy ORM (21 bảng: 20 core + worker_heartbeats)
  schemas/      # Pydantic v2 request/response schemas
  services/     # storage.py, quota_guard.py, audio_engine.py, audio_provider.py, cloud_ai.py, assistant.py, job_runner.py
  workers/      # queue.py (SKIP LOCKED), main.py (standalone entrypoint)
```

- **Exceptions**: `StudioError` → `ValidationError` (non-retryable), `DatabaseError`, `StorageError`, `ProcessingError`, `WorkerError`, `ExternalAPIError`.
- **Structured Logging**: `app/core/logging.py` tự động ẩn PostgreSQL DSN, `X-Amz-Signature`, `GEMINI_API_KEY`, `SUPABASE_SECRET_KEY`, `B2_KEY`.
