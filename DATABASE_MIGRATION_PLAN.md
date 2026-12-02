# DATABASE MIGRATION PLAN — AI DJ STUDIO (M3 Phase 0)

## 1. Hiện Trạng Database

### A. Local SQLite (`backend/aidjstudio.db`)
Hiện có **18 bảng** với dữ liệu dev/test:
- `profiles` (1), `projects` (1), `source_tracks` (1), `audio_analysis` (1), `song_structure_segments` (4), `beat_maps` (1), `stems` (1), `asset_licenses` (2), `beat_library` (14), `sample_assets` (5), `remix_versions` (4), `remix_tracks` (20), `arrangement_sections` (22), `audio_jobs` (10), `project_versions` (2), `app_settings` (1), `usage_logs` (38), `export_files` (10).

### B. Live Supabase PostgreSQL (`aws-1-ap-southeast-1.pooler.supabase.com:5432`)
- Kết nối qua **Session Pooler (IPv4)** với `psycopg[binary]==3.2.4` (`sslmode=require`).
- Đã có **18 bảng** được tạo tạm thời bằng `Base.metadata.create_all(bind=engine)` trong lúc test kết nối.
- **Chưa có bảng `alembic_version`** (chưa quản lý migration theo version).

---

## 2. Phân Tích Tương Thích & Vấn Đề Phát Hiện

1. **Mismatch giữa `entities.py` và `supabase/migrations/0001_initial_schema.sql`**:
   - `0001_initial_schema.sql` dùng kiểu `UUID`, còn `entities.py` dùng `String(36)` (`VARCHAR(36)`). Khi chạy `create_all()`, Postgres đã tạo cột `VARCHAR(36)`.
   - **Đề xuất**: Giữ `String(36)` trên SQLAlchemy (tương thích 100% cả SQLite lẫn PostgreSQL mà không cần ép kiểu UUID phức tạp ở app layer), hoặc chuẩn hóa rõ trong Alembic migration đầu tiên khớp chính xác với `entities.py`!
2. **Kiểu `Integer` vs `BigInteger` cho dung lượng file**:
   - `source_tracks.file_size_bytes`, `stems.file_size_bytes`, `sample_assets.file_size_bytes`, `export_files.file_size_bytes`, `usage_logs.bytes_delta` hiện là `Integer` (32-bit max 2.14 GB) trong `entities.py`. Cần nâng lên `BigInteger` trong migration để an toàn tuyệt đối.
3. **Kiểu `JSON` vs `JSONB` trên PostgreSQL**:
   - `entities.py` dùng `JSON`. Trên PostgreSQL nên dùng `JSON().with_variant(JSONB(), "postgresql")` để giữ tương thích SQLite khi test unit và tận dụng `JSONB` trên Supabase!
4. **Cơ chế kết nối (Direct vs Session Pooler vs Transaction Pooler)**:
   - Direct `db.<ref>.supabase.co` chỉ phân giải IPv6 (lỗi `getaddrinfo` trên mạng IPv4 Windows).
   - **Session Pooler** (`aws-1-ap-southeast-1.pooler.supabase.com:5432`, `psycopg` v3) hỗ trợ đầy đủ prepared statements và Alembic DDL migrations.
   - Do đó chọn **Session Pooler** là phương án chính thức cho cả Backend lẫn Alembic.
5. **Bảng mới đề xuất bổ sung (nếu duyệt)**:
   - `assistant_conversations` và `assistant_messages` để lưu lịch sử chat AI Producer Assistant bền vững.
   - Không tạo bảng trùng chức năng với 18 bảng hiện có (`profiles`, `projects`, `source_tracks`, `audio_analysis`, `audio_jobs`, `export_files`, v.v.).

---

## 3. Chiến Lược Migration An Toàn (Zero Data Loss)

1. **Bước 1 – Backup**:
   - Sao lưu file `backend/aidjstudio.db` thành `backend/aidjstudio.db.bak.<timestamp>` trước mọi thao tác.
   - Export dump dữ liệu từ Supabase hiện tại (nếu có dữ liệu quan trọng).
2. **Bước 2 – Khởi tạo Alembic (`backend/alembic/`)**:
   - Cấu hình `alembic.ini` và `alembic/env.py` đọc `DATABASE_URL` từ `app.core.config.get_settings().database_url`.
   - Tạo baseline migration `0001_baseline_schema` (khớp 18 bảng hiện có) và stamp/verify trên Supabase.
   - Tạo migration `0002_pg_types_and_assistant_history` (`BigInteger` cho file sizes, `JSONB` variant trên Postgres, thêm `started_at`/`completed_at` cho `audio_jobs`, thêm `assistant_conversations` & `assistant_messages`, có đầy đủ `upgrade()` và `downgrade()`).
3. **Bước 3 – Script Migrate Dữ Liệu SQLite → Supabase (Idempotent)**:
   - Viết script `backend/scripts/migrate_sqlite_to_postgres.py` đọc từ SQLite và `ON CONFLICT DO NOTHING` sang PostgreSQL theo đúng thứ tự khóa ngoại (`profiles` → `projects` → `source_tracks` → ...).
   - Không xóa `aidjstudio.db` sau khi migrate; giữ nguyên làm bản backup local.
4. **Bước 4 – Loại bỏ `create_all()` ngầm ở Production**:
   - Chỉ chạy `Base.metadata.create_all` khi `APP_ENV=test` hoặc SQLite dev; production dùng `alembic upgrade head`.

---

## 4. Test Strategy Cho Phase 1

- **Migration Test**: Chạy `alembic upgrade head` → kiểm tra 20 bảng + indexes + `alembic downgrade -1` → `alembic upgrade head`.
- **Persistence Integration Test**: Tạo Project → Upload Track → Chạy Analysis → Tạo Job → Export → Mở session DB mới kiểm tra dữ liệu vẫn còn nguyên trên Supabase PostgreSQL.
- **Health Check Test**: Kiểm tra `GET /health/database` trả `200 OK` (và `503` khi DB mất kết nối) mà không lộ `DATABASE_URL` hay password.

---

## 5. Các Quyết Định Cần Chủ Dự Án Xác Nhận Trước Khi Triển Khai Phase 1

1. **Dữ liệu hiện tại trong `aidjstudio.db` (1 project, 4 remixes, 10 exports)**: Bạn muốn **migrate sang Supabase** hay giữ Supabase sạch và chỉ seed `beat_library` + `profiles`?
2. **Giữ `String(36)` trên PostgreSQL** (tương thích 100% cả SQLite lẫn Postgres) hay ép chuyển toàn bộ sang kiểu `UUID` native của Postgres? *(Khuyến nghị: giữ `String(36)` + `BigInteger` + `JSONB` để ổn định nhất và không phá vỡ SQLite tests)*.
3. **Xác nhận bắt đầu triển khai M3 – Phase 1 (Alembic + PostgreSQL hardening + Persistence tests)**.
