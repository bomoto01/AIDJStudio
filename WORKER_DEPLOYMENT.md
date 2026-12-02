# WORKER DEPLOYMENT — AI DJ STUDIO (M4)

## Chạy Worker Độc Lập (Local / Cloud Container)
```powershell
cd backend
.\.venv\Scripts\python.exe -m app.workers.main
```

## Biến Môi Trường Worker
- `SUPABASE_DATABASE_URL` (hoặc `DATABASE_URL`)
- `STORAGE_PROVIDER=b2` + `S3_*`
- `WORKER_ID` (tùy chọn, mặc định tự sinh `worker-<hex>`)
- `WORKER_POLL_INTERVAL=2.0` (giây)
- `JOB_TIMEOUT_SECONDS=300`

## Lưu Ý
- Worker ghi heartbeat vào bảng `worker_heartbeats` mỗi chu kỳ poll.
- Có thể chạy 1 hoặc nhiều worker; PostgreSQL `SKIP LOCKED` đảm bảo không 2 worker nào claim trùng 1 job.
