# Kiến Trúc Lưu Trữ & Quota Guard — AI DJ STUDIO

## 1. Storage Adapters ([storage.py](file:///d:/Project/AIDJStudio/backend/app/services/storage.py))
- **`b2` / `s3` (Backblaze B2 S3-compatible)**: Dùng `boto3` (`s3v4`, `addressing_style="path"`, `request_checksum_calculation="when_required"`) để sinh Presigned `put_object` / `get_object` URL và `httpx.put` khi upload.
- **`r2` (Cloudflare R2)**: S3-compatible presigned URL.
- **`local`**: Lưu trên ổ đĩa local với HMAC-SHA256 signed media URL (`/api/media/stream`).
- **Chính sách Strict Provider**: Không tự động chuyển từ `b2` sang `local` hay dịch vụ trả phí khi lỗi.

## 2. Storage Quota Guard ([quota_guard.py](file:///d:/Project/AIDJStudio/backend/app/services/quota_guard.py))
Phân biệt rõ 3 chỉ số trong `GET /api/system/overview`:
- **`application_quota_bytes`**: `8 GB` (giới hạn ứng dụng, không phải giới hạn hóa đơn của Backblaze).
- **`warning_threshold_bytes`**: `6 GB` (`warning_active = true` khi vượt).
- **`actual_bucket_bytes`**: Dung lượng thực tế đang dùng trên bucket B2 (truy vấn qua `list_objects_v2`), fail-closed (`503`) nếu không xác minh được.
- **`reserved_upload_bytes`**: Dung lượng đang giữ chỗ cho tối đa `2` lượt upload đồng thời (mỗi file tối đa `100 MB`), luôn giải phóng trong `finally`.
