# M5 DEPLOYMENT GUIDE — AI DJ STUDIO

1. **Alembic Migration**:
   ```powershell
   cd backend
   .\.venv\Scripts\alembic.exe upgrade head
   ```
   Kiểm tra `alembic current` → `0004_m5_analysis_stems (head)`.
2. **Chạy API & Standalone Worker**:
   - API: `.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
   - Worker: `.\.venv\Scripts\python.exe -m app.workers.main`
   - Frontend: `cd frontend && npm run build && npm run start`
3. **Cấu hình Cloud GPU Demucs (tùy chọn)**:
   - Đặt `CLOUD_GPU_WORKER_URL` và `CLOUD_GPU_WORKER_TOKEN` trong `backend/.env` khi có endpoint GPU hỗ trợ `POST /separate`.
