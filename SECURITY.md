# Bảo Mật — AI DJ STUDIO

1. **Owner-Only Access**: Mọi endpoint `/api/*` (trừ `/api/auth/login`, `/api/media/stream` có chữ ký HMAC, và `/health`) đều yêu cầu JWT hợp lệ thuộc về `OWNER_EMAIL`.
2. **Signed Media URLs**: File âm thanh không mở public trực tiếp; sử dụng `HMAC-SHA256` token có thời hạn (`exp`) hoặc R2 Presigned URL.
3. **Database RLS**: File migration PostgreSQL bật Row Level Security (`owner_only_*`) trên các bảng dữ liệu.
4. **AI Assistant Safety**: Trợ lý AI không được phép truy cập trực tiếp database hay sinh SQL/shell command. Mọi yêu cầu tiếng Việt đều đi qua `ALLOWED_ACTIONS` allowlist và Pydantic validation.
5. **Secrets Hygiene**: Không commit `.env`, API keys, JWT secrets. Kiểm tra `.gitignore` trước khi push.
