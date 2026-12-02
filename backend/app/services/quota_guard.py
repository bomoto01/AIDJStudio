"""Thread-safe Application Storage Quota Guard (8 GB cap, 6 GB warn, 100 MB file max, 2 concurrent uploads)."""

from __future__ import annotations

import threading
import uuid

from fastapi import HTTPException

from app.core.config import Settings, get_settings
from app.services.storage import StorageService

APP_QUOTA_BYTES = 8 * 1024 * 1024 * 1024       # 8 GB application quota
WARNING_THRESHOLD_BYTES = 6 * 1024 * 1024 * 1024  # 6 GB warning threshold
MAX_FILE_BYTES = 100 * 1024 * 1024             # 100 MB max single file
MAX_CONCURRENT_UPLOADS = 2


class StorageQuotaGuard:
    """Tracks in-flight upload reservations and enforces fail-closed storage quota."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._reservations: dict[str, int] = {}

    def reserve(self, size_bytes: int, settings: Settings | None = None) -> str:
        cfg = settings or get_settings()
        max_file = min(MAX_FILE_BYTES, cfg.max_upload_mb * 1024 * 1024)
        if size_bytes <= 0:
            raise HTTPException(status_code=400, detail="File tải lên rỗng.")
        if size_bytes > max_file:
            raise HTTPException(status_code=413, detail=f"File vượt quá giới hạn tối đa {cfg.max_upload_mb} MB.")

        storage = StorageService(cfg)
        try:
            actual_bytes = storage.get_actual_usage_bytes()
        except Exception as exc:
            # Fail closed when quota state cannot be verified
            raise HTTPException(
                status_code=503,
                detail=f"Không thể xác minh dung lượng Storage (fail-closed): {exc}",
            ) from exc

        with self._lock:
            if len(self._reservations) >= MAX_CONCURRENT_UPLOADS:
                raise HTTPException(
                    status_code=429,
                    detail=f"Đã đạt giới hạn {MAX_CONCURRENT_UPLOADS} lượt upload đồng thời. Vui lòng chờ giây lát.",
                )
            reserved_total = sum(self._reservations.values())
            if actual_bytes + reserved_total + size_bytes > APP_QUOTA_BYTES:
                raise HTTPException(
                    status_code=507,
                    detail="Đã vượt quá giới hạn dung lượng ứng dụng (8 GB). Không tự động xóa dữ liệu hoặc nâng cấp gói.",
                )
            res_id = str(uuid.uuid4())
            self._reservations[res_id] = size_bytes
            return res_id

    def release(self, reservation_id: str | None) -> None:
        if not reservation_id:
            return
        with self._lock:
            self._reservations.pop(reservation_id, None)

    def get_status(self, settings: Settings | None = None) -> dict:
        cfg = settings or get_settings()
        storage = StorageService(cfg)
        quota_verified = True
        try:
            actual_bytes = storage.get_actual_usage_bytes()
        except Exception:
            actual_bytes = -1
            quota_verified = False

        with self._lock:
            reserved_bytes = sum(self._reservations.values())
            active_uploads = len(self._reservations)

        effective_used = max(0, actual_bytes) + reserved_bytes
        return {
            "application_quota_bytes": APP_QUOTA_BYTES,
            "warning_threshold_bytes": WARNING_THRESHOLD_BYTES,
            "actual_bucket_bytes": actual_bytes,
            "reserved_upload_bytes": reserved_bytes,
            "active_uploads": active_uploads,
            "max_concurrent_uploads": MAX_CONCURRENT_UPLOADS,
            "max_file_bytes": min(MAX_FILE_BYTES, cfg.max_upload_mb * 1024 * 1024),
            "warning_active": quota_verified and effective_used >= WARNING_THRESHOLD_BYTES,
            "quota_verified": quota_verified,
            "provider": storage.provider_name,
        }


quota_guard = StorageQuotaGuard()
