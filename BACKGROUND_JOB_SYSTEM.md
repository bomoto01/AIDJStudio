# BACKGROUND JOB SYSTEM — AI DJ STUDIO (M4)

## Job Lifecycle
`queued` → `running` → `completed` (hoặc `retrying` với exponential backoff `2^retries * 5s` tối đa `max_retries=3` → `failed`, hoặc `cancelled`).

## API Endpoints
- `POST /api/jobs` — Tạo job (`idempotency_key` chống trùng), trả `202` với `{"job_id", "status": "queued"}`.
- `GET /api/jobs/{job_id}` — Trả `status`, `progress`, `current_stage`, `error_message`, `retry_count`, `worker_id`, `started_at`, `completed_at`.
- `POST /api/jobs/{job_id}/cancel` — Hủy an toàn; worker kiểm tra `is_job_cancelled()` giữa các bước.
- `POST /api/jobs/{job_id}/retry` — Đưa job vào `queued` nếu chưa vượt `max_retries`.

## PostgreSQL Queue & Recovery
- Claim job bằng `SELECT ... FOR UPDATE SKIP LOCKED` trên PostgreSQL.
- `recover_stale_jobs()` tự động phát hiện job `running`/`processing` có worker heartbeat mất/quá hạn để chuyển sang `retrying` hoặc `failed`.
