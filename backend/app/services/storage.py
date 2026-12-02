"""Backblaze B2 / Cloudflare R2 (S3-compatible) & Local Signed Storage adapters."""

from pathlib import Path
import shutil
import time

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import ClientError
import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import StorageError
from app.core.security import create_signed_media_token


class StorageService:
    """Unified storage interface supporting Backblaze B2, Cloudflare R2, and local signed storage."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.use_s3 = False
        self.bucket_name = ""
        self._s3 = None

        if self.settings.storage_provider in {"b2", "s3"}:
            if not self.settings.s3_configured:
                raise RuntimeError("STORAGE_PROVIDER=b2/s3 nhưng thiếu cấu hình S3_ENDPOINT_URL / S3_ACCESS_KEY_ID / S3_SECRET_ACCESS_KEY.")
            self.use_s3 = True
            self.bucket_name = self.settings.s3_bucket_name
            self._s3 = boto3.client(
                "s3",
                endpoint_url=self.settings.s3_endpoint_url,
                aws_access_key_id=self.settings.s3_access_key_id,
                aws_secret_access_key=self.settings.s3_secret_access_key,
                config=BotoConfig(
                    signature_version="s3v4",
                    s3={"addressing_style": "path"},
                    request_checksum_calculation="when_required",
                    response_checksum_validation="when_required",
                ),
                region_name=self.settings.s3_region or "us-east-005",
            )
        elif self.settings.storage_provider == "r2":
            if not self.settings.r2_configured:
                raise RuntimeError("STORAGE_PROVIDER=r2 nhưng thiếu cấu hình R2_*.")
            self.use_s3 = True
            self.bucket_name = self.settings.r2_bucket_name
            self._s3 = boto3.client(
                "s3",
                endpoint_url=f"https://{self.settings.r2_account_id}.r2.cloudflarestorage.com",
                aws_access_key_id=self.settings.r2_access_key_id,
                aws_secret_access_key=self.settings.r2_secret_access_key,
                config=BotoConfig(signature_version="s3v4"),
                region_name="auto",
            )

    @property
    def provider_name(self) -> str:
        if self.use_s3:
            return self.settings.storage_provider
        return "local"

    def local_path_for(self, storage_key: str) -> Path:
        safe_rel = Path(storage_key.lstrip("/").replace("..", ""))
        full = self.settings.storage_path / safe_rel
        full.parent.mkdir(parents=True, exist_ok=True)
        return full

    def _put_presigned(self, storage_key: str, data: bytes, content_type: str) -> None:
        assert self._s3 is not None
        last_exc: Exception | None = None
        for attempt in range(3):
            put_url = self._s3.generate_presigned_url(
                "put_object",
                Params={"Bucket": self.bucket_name, "Key": storage_key, "ContentType": content_type},
                ExpiresIn=600,
            )
            try:
                resp = httpx.put(put_url, content=data, headers={"Content-Type": content_type}, timeout=120.0)
                if resp.status_code in {500, 502, 503, 504} and attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                resp.raise_for_status()
                # Verify object exists and size matches on B2 (do not trust HTTP 200 blindly)
                meta = self.get_metadata(storage_key)
                if int(meta.get("content_length", -1)) != len(data):
                    raise StorageError(f"Kích thước file trên B2 không khớp sau upload ({storage_key}).", retryable=True)
                return
            except (httpx.TransportError, httpx.HTTPStatusError, StorageError) as exc:
                last_exc = exc
                if attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise StorageError(f"Upload lên B2 thất bại sau 3 lần thử: {exc}", retryable=True) from exc
        if last_exc:
            raise StorageError(str(last_exc), retryable=True) from last_exc

    def exists(self, storage_key: str) -> bool:
        if self.use_s3 and self._s3 is not None:
            try:
                self._s3.head_object(Bucket=self.bucket_name, Key=storage_key)
                return True
            except ClientError:
                return False
        return self.local_path_for(storage_key).exists()

    def get_metadata(self, storage_key: str) -> dict:
        if self.use_s3 and self._s3 is not None:
            head = self._s3.head_object(Bucket=self.bucket_name, Key=storage_key)
            return {
                "storage_key": storage_key,
                "provider": self.provider_name,
                "content_length": int(head.get("ContentLength", 0)),
                "content_type": head.get("ContentType", "application/octet-stream"),
                "etag": str(head.get("ETag", "")).strip('"'),
            }
        p = self.local_path_for(storage_key)
        if not p.exists():
            raise FileNotFoundError(f"Không tìm thấy file: {storage_key}")
        return {
            "storage_key": storage_key,
            "provider": "local",
            "content_length": p.stat().st_size,
            "content_type": "application/octet-stream",
            "etag": "",
        }

    def save_bytes(self, storage_key: str, data: bytes, content_type: str = "application/octet-stream") -> int:
        if self.use_s3 and self._s3 is not None:
            self._put_presigned(storage_key, data, content_type)
        target = self.local_path_for(storage_key)
        target.write_bytes(data)
        return len(data)

    def save_file(self, storage_key: str, src_path: Path, content_type: str = "application/octet-stream") -> int:
        data = src_path.read_bytes()
        size = len(data)
        if self.use_s3 and self._s3 is not None:
            self._put_presigned(storage_key, data, content_type)
        target = self.local_path_for(storage_key)
        if src_path.resolve() != target.resolve():
            shutil.copy2(src_path, target)
        return size

    def ensure_local_copy(self, storage_key: str) -> Path:
        """Return a local file path for audio processing, downloading from Cloud S3/B2/R2 if needed."""
        target = self.local_path_for(storage_key)
        if target.exists():
            return target
        if self.use_s3 and self._s3 is not None:
            self._s3.download_file(self.bucket_name, storage_key, str(target))
            return target
        raise FileNotFoundError(f"Không tìm thấy file âm thanh: {storage_key}")

    def delete(self, storage_key: str) -> None:
        if self.use_s3 and self._s3 is not None:
            self._s3.delete_object(Bucket=self.bucket_name, Key=storage_key)
        target = self.local_path_for(storage_key)
        if target.exists():
            target.unlink()

    def get_signed_url(self, storage_key: str, expires_in: int = 3600) -> str:
        if self.use_s3 and self._s3 is not None:
            return self._s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket_name, "Key": storage_key},
                ExpiresIn=expires_in,
            )
        sig, exp = create_signed_media_token(storage_key, expires_in=expires_in)
        return f"{self.settings.backend_url}/api/media/stream?key={storage_key}&sig={sig}&exp={exp}"

    def total_local_bytes(self) -> int:
        root = self.settings.storage_path
        if not root.exists():
            return 0
        return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())

    def get_actual_usage_bytes(self) -> int:
        """Query live bucket usage from Backblaze B2/R2, or local storage when provider=local."""
        if self.use_s3 and self._s3 is not None:
            total = 0
            paginator = self._s3.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self.bucket_name):
                for obj in page.get("Contents", []):
                    total += int(obj.get("Size", 0))
            return total
        return self.total_local_bytes()
