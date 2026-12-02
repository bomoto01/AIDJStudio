# M8 Backblaze B2 Storage Production Readiness

## 1. Verified Configuration
- **Provider:** Backblaze B2 S3-Compatible API (`STORAGE_PROVIDER=b2`).
- **Bucket Privacy:** Private bucket (`aidjstudio-media-2026`); no public anonymous listing.
- **Access:** Presigned URLs (3600s expiry) and HTTP Range streaming supported.
- **Quota Guard:** `StorageQuotaGuard` checks actual bucket usage (`MAX_CLOUD_STORAGE_MB=9500`, warning threshold active) and fails closed if B2 cannot be reached.

## 2. Upload & Cleanup Safety
- Max upload size: `MAX_UPLOAD_MB=100` (20 MB for custom library samples).
- Magic-byte + extension + filename sanitization (`Path(filename).name`) active on all upload routes.
- `POST /api/storage/cleanup` only removes unreferenced local `tmp/`/`cache/` files and never deletes referenced B2 objects or source tracks.
