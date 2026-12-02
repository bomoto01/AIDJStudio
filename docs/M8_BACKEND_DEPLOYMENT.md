# M8 Backend Production Deployment Guide

## 1. Production Server
- **Container:** `backend/Dockerfile` (Python 3.12-slim + FFmpeg + libsndfile1).
- **Command:** `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`
- **Startup Validation:** `settings.validate_production_config()` runs in FastAPI `lifespan` and aborts startup in `APP_ENV=production` if dev `JWT_SECRET`, dev `OWNER_PASSWORD`, or `sqlite` is configured.

## 2. Health & Security
- `GET /health`: API liveness & storage provider check.
- `GET /health/database`: PostgreSQL `SELECT 1` connectivity check.
- `GET /health/storage`: B2 bucket & quota verification check.
- Security: `SecurityHeadersMiddleware`, CORS restricted to `FRONTEND_URL`, and `POST /api/auth/login` rate-limited (10 failed attempts/60s/IP -> `429`).
- Environment template: `backend/.env.example`.
