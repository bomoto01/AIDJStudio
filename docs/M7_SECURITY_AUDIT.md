# M7 Application Security Audit

**Date:** 2026-12-03  
**Scope:** Authentication, Authorization, API Security, File Upload, Database, Secrets & Logging  

---

## 1. Findings & Mitigations

| Domain | Finding | Severity | M7 Mitigation |
|---|---|---|---|
| **Authentication** | `POST /api/auth/login` had no brute-force rate limit. | `MEDIUM` | Added in-memory sliding-window rate limiter (10 attempts / 60s per client IP) returning `429 Too Many Requests`. |
| **Default Credentials** | `config.py` has dev defaults (`owner_password="aidjstudio2026"`, `jwt_secret="dev-only-..."`) used when `.env` omits them. | `MEDIUM` (if deployed to prod without `.env`) | Do NOT auto-overwrite `.env`. Added `Settings.get_security_posture()` to surface a non-sensitive warning in `/api/system/overview` if default dev credentials are active in non-development mode. |
| **Authorization** | `projects.py` relied solely on single-owner JWT without `Project.owner_id == owner.id` filter. | `LOW` | Added explicit `owner_id` scoping on `list_projects`, `get_project`, `update_project`, `duplicate_project`, `delete_project`. |
| **HTTP Security Headers** | Missing `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` headers. | `LOW` | Added `SecurityHeadersMiddleware` in `backend/app/main.py`. |
| **File Upload Security** | Magic-byte validation + extension whitelist + size limit + `StorageQuotaGuard` already active in `tracks.py` and `library.py`. | `PASS` | Verified `Path(filename).name` sanitization prevents path traversal; presigned URLs expire in 3600s. |
| **Database & SQLi** | All queries use SQLAlchemy ORM parameterized bindings; Alembic manages schema migrations. | `PASS` | Verified zero raw unparameterized SQL interpolation. |
| **Secrets & Logging** | `backend/app/core/logging.py` redacts API keys, tokens, and presigned URLs; Gemini API key stays backend-only. | `PASS` | Verified zero secrets in `frontend/src/` and `.env` excluded from Git. |
