# Hướng Dẫn Triển Khai Cloud (Free-Tier) — AI DJ STUDIO

## 1. Database: Supabase PostgreSQL (Free Tier)
1. Tạo project miễn phí trên Supabase.
2. Chạy file SQL [0001_initial_schema.sql](file:///d:/Project/AIDJStudio/supabase/migrations/0001_initial_schema.sql) trong SQL Editor.
3. Lấy `DATABASE_URL` dạng `postgresql+psycopg://...` điền vào biến môi trường Backend.

## 2. Object Storage: Cloudflare R2 (Free Tier 10GB/tháng)
1. Tạo bucket `aidjstudio-media` trên Cloudflare R2.
2. Tạo R2 API Token và cấu hình `STORAGE_PROVIDER=r2`, `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`.

## 3. Backend API: Render / Railway / Koyeb / Fly.io (Free Tier)
- Root directory: `backend`
- Build command: `pip install -r requirements.txt` (cần image có `ffmpeg`)
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

## 4. Frontend: Vercel (Free Hobby Tier)
- Root directory: `frontend`
- Environment variable: `NEXT_PUBLIC_API_URL=https://<backend-url>`

## 5. Cloud GPU Worker cho Demucs (Tùy chọn miễn phí)
- Triển khai notebook/Space `htdemucs` miễn phí trên Hugging Face Spaces hoặc Google Colab và điền URL vào `CLOUD_GPU_WORKER_URL`.
