# M4 ARCHITECTURE AUDIT — AI DJ STUDIO

**Commit cơ sở**: `6bd0037` (branch `main`, remote `https://github.com/bomoto01/AIDJStudio.git`)  
**Uncommitted preserved**: `frontend/tsconfig.tsbuildinfo`

## 1. Kiến Trúc Hiện Tại & Điểm Tái Sử Dụng
- **Storage**: `StorageService` ([storage.py](file:///d:/Project/AIDJStudio/backend/app/services/storage.py)) đã có presigned PUT/GET, retry `500/502/503/504`, `get_actual_usage_bytes()`, và `StorageQuotaGuard` (`8GB/6GB/100MB/2 concurrent`). Cần bổ sung `exists()`, `get_metadata()`, và xác minh file thực sự tồn tại trên B2 sau upload.
- **Job System**: Đã có bảng `audio_jobs` trong PostgreSQL/SQLite và `job_runner.py` (`create_job`, `run_job_async`). Cần mở rộng trạng thái (`queued`, `running`, `retrying`, `completed`, `failed`, `cancelled`), thêm `current_stage`, `max_retries`, `next_retry_at`, `worker_id`, và bảng `worker_heartbeats` qua Alembic `0003`.
- **Worker**: Hiện chưa có worker process độc lập (`python -m app.workers.main`); tác vụ `editor/render` chạy qua `asyncio.create_task` trong FastAPI process.
- **Error Handling & Logging**: Chưa có exception hierarchy thống nhất (`app/core/exceptions.py`) và structured logger lọc secret (`app/core/logging.py`).
- **Audio Processing**: `audio_engine.py` hoạt động tốt; cần bọc sau `AudioProcessingProvider` abstraction để phân tách local dev vs cloud worker vs unavailable GPU (`CloudStemAdapter`).

## 2. Technical Debt & Rủi Ro
1. Nếu API restart giữa chừng, job `running` bị kẹt nếu không có cơ chế recovery/stale-heartbeat check.
2. Chưa có `POST /api/jobs` và `GET /api/jobs/{job_id}` chuẩn hóa ngoài `/api/system/jobs/{job_id}`.
3. `StorageService` chưa xác minh `head_object` sau khi upload xong lên B2.

## 3. Phương Án Triển Khai M4
1. **B2 Hardening**: Bổ sung `exists()`, `get_metadata()`, verify `head_object` sau upload trong `StorageService`, tài liệu `B2_STORAGE_HARDENING.md`.
2. **Backend Core**: `app/core/exceptions.py` + `app/core/logging.py` (sanitize secrets/presigned URLs).
3. **Alembic `0003_m4_job_worker_hardening`**: Thêm `current_stage`, `max_retries`, `next_retry_at`, `worker_id` vào `audio_jobs` + tạo bảng `worker_heartbeats`.
4. **PostgreSQL-backed Queue & Standalone Worker (`app/workers/main.py`)**: Claim job an toàn bằng `SELECT ... FOR UPDATE SKIP LOCKED` (PostgreSQL) hoặc atomic update (SQLite), heartbeat, exponential backoff retry, cancellation check, stale job recovery.
5. **Cloud Audio Processing Abstraction (`app/services/audio_provider.py`)**: `AudioProcessingProvider` phân biệt Local / Cloud / GPU / Unavailable.
6. **Frontend & API**: Chuẩn hóa `POST /api/jobs`, `GET /api/jobs/{job_id}`, cập nhật polling & trạng thái job thân thiện trên UI.
