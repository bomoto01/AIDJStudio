# Bảo Mật Database — AI DJ STUDIO

1. **Credentials chỉ ở Backend**: `SUPABASE_DATABASE_URL`, `DATABASE_URL` chỉ đọc qua `Settings` tại backend. Frontend tuyệt đối không truy cập DB trực tiếp.
2. **Không lộ secrets trong log/health**: `GET /health/database` chỉ trả `status` và `dialect` (`postgresql`/`sqlite`), không trả connection string hay stack trace.
3. **Không chứa password trong migrations**: Toàn bộ script Alembic lấy URL từ `app.core.config.get_settings().active_database_url`.
4. **AI Assistant Persistence an toàn**: Lưu `structured_actions` đã qua `ALLOWED_ACTIONS` validation; không lưu API key hay token vào nội dung tin nhắn.
