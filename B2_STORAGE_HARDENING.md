# B2 STORAGE HARDENING — AI DJ STUDIO (M4)

- **Interface thống nhất**: [storage.py](file:///d:/Project/AIDJStudio/backend/app/services/storage.py) (`save_bytes`, `save_file`, `ensure_local_copy`, `delete`, `exists`, `get_metadata`, `get_signed_url`, `get_actual_usage_bytes`).
- **Retry & Backoff**: Presigned `PUT` retry tối đa 3 lần với backoff (`0.5s`, `1.0s`) cho lỗi `500/502/503/504` hoặc `httpx.TransportError`.
- **Integrity Verification**: Sau mỗi upload lên B2, gọi `head_object` (`get_metadata`) xác minh file tồn tại và `content_length == len(data)` (không tin HTTP 200 đơn thuần).
- **Quota Guard**: `8 GB` app cap, `6 GB` warning, `100 MB` max file, `2` concurrent uploads, fail-closed (`503`) khi không xác minh được dung lượng B2.
- **Health Endpoint**: `GET /health/storage` kiểm tra trạng thái storage & quota không lộ secrets.
