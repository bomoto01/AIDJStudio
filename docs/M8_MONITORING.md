# M8 Monitoring & Structured Logging

## 1. Health Endpoints
- `GET /health`: API availability + active storage provider.
- `GET /health/database`: Supabase PostgreSQL connectivity.
- `GET /health/storage`: Backblaze B2 bucket reachability + actual usage bytes.
- `GET /api/jobs` & `GET /api/system/overview`: Worker heartbeat, job queue status, retry counts, and sanitized error messages.

## 2. Structured Logging (`backend/app/core/logging.py`)
- Outputs JSON logs with timestamp, level, event name, and metadata.
- Automatically redacts API keys, Bearer tokens, passwords, and presigned URLs.
- Does not log raw audio payloads or sensitive user data.
