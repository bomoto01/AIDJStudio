# Backblaze B2 End-to-End Verification (Milestone M2)

## 1. Repository & Architecture Audit
- **Branch**: `main` (base commit `9ffd520`)
- **Storage Provider**: Backblaze B2 S3-compatible (`STORAGE_PROVIDER=b2`, bucket `aidjstudio-media-2026`, endpoint `https://s3.us-east-005.backblazeb2.com`).
- **Database**: Lưu metadata (`storage_key`, `storage_provider`, `file_size_bytes`, `duration_seconds`, `sample_rate`, `channels`) trong `source_tracks`, `export_files`, `remix_versions`, `stems`. **Không** lưu credentials hay signed URL dài hạn trong database.

## 2. Xác Minh Thực Tế (Real B2 Verification)
| Hạng mục | Kết quả | Chi tiết xác minh |
| :--- | :--- | :--- |
| Upload WAV & MP3 lên B2 | **PASSED** | `POST /api/tracks/upload` lưu object lên B2, kiểm tra magic bytes & chống trùng (`409`). |
| Signed URL & HTTP Range | **PASSED** | `GET` presigned URL trả `206 Partial Content` với header `Range: bytes=0-1023` và `Content-Range`. |
| Expired Signed URL | **PASSED** | Signed URL hết hạn (`exp=1`) bị từ chối `403`. |
| FFmpeg Multi-track Render → B2 | **PASSED** | `POST /api/editor/render` (HTTP `202`) render MP3 bằng FFmpeg, upload lên B2, tải về khớp `file_size_bytes`. |
| Quota Guard (8GB/6GB/100MB/2 conc) | **PASSED** | Từ chối `>100MB` (`413`), `>2 concurrent` (`429`), `>8GB` (`507`), fail-closed (`503`). |
| Strict Provider / Local Fallback | **PASSED** | `STORAGE_PROVIDER=b2` thiếu key báo `RuntimeError` (không silent fallback). `STORAGE_PROVIDER=local` hoạt động bình thường. |
| Security Audit | **PASSED** | Bucket Private, không lộ `S3_SECRET_ACCESS_KEY` ở frontend/API/Git, kiểm tra ownership trước download/delete. |
