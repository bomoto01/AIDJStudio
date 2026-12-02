# Hướng Dẫn Cấu Hình Supabase PostgreSQL — AI DJ STUDIO

1. Tạo project miễn phí trên Supabase (Free Tier: 500 MB DB).
2. Lấy chuỗi kết nối **Session Pooler (IPv4)** từ *Project Settings → Database → Connection string* (port `5432`):
   ```env
   SUPABASE_DATABASE_URL=postgresql+psycopg://postgres.<PROJECT_REF>:<DB_PASSWORD>@aws-1-ap-southeast-1.pooler.supabase.com:5432/postgres?sslmode=require
   ```
3. Lưu vào `backend/.env` (không commit `.env` lên Git).
4. Chạy migration bằng Alembic tại thư mục `backend/`:
   ```powershell
   .\.venv\Scripts\alembic.exe current
   .\.venv\Scripts\alembic.exe upgrade head
   ```
5. Kiểm tra endpoint health: `GET /health/database` trả `{"status": "ok", "dialect": "postgresql"}`.
