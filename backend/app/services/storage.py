"""Cloudflare R2 & Local Signed Storage adapters."""

from pathlib import Path
from typing import BinaryIO
import shutil

import boto3
from botocore.client import Config as BotoConfig

from app.core.config import Settings, get_settings
from app.core.security import create_signed_media_token


class StorageService:
    """Unified storage interface supporting Cloudflare R2 (free 10GB) and local signed storage."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.use_r2 = self.settings.storage_provider == "r2" and self.settings.r2_configured
        self._s3 = None
        if self.use_r2:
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
        return "r2" if self.use_r2 else "local"

    def local_path_for(self, storage_key: str) -> Path:
        safe_rel = Path(storage_key.lstrip("/").replace("..", ""))
        full = self.settings.storage_path / safe_rel
        full.parent.mkdir(parents=True, exist_ok=True)
        return full

    def save_bytes(self, storage_key: str, data: bytes, content_type: str = "application/octet-stream") -> int:
        if self.use_r2 and self._s3 is not None:
            self._s3.put_object(
                Bucket=self.settings.r2_bucket_name,
                Key=storage_key,
                Body=data,
                ContentType=content_type,
            )
            return len(data)
        target = self.local_path_for(storage_key)
        target.write_bytes(data)
        return len(data)

    def save_file(self, storage_key: str, src_path: Path, content_type: str = "application/octet-stream") -> int:
        size = src_path.stat().st_size
        if self.use_r2 and self._s3 is not None:
            with src_path.open("rb") as fh:
                self._s3.upload_fileobj(
                    fh,
                    self.settings.r2_bucket_name,
                    storage_key,
                    ExtraArgs={"ContentType": content_type},
                )
            return size
        target = self.local_path_for(storage_key)
        if src_path.resolve() != target.resolve():
            shutil.copy2(src_path, target)
        return size

    def ensure_local_copy(self, storage_key: str) -> Path:
        """Return a local file path for audio processing, downloading from R2 if needed."""
        target = self.local_path_for(storage_key)
        if target.exists():
            return target
        if self.use_r2 and self._s3 is not None:
            self._s3.download_file(self.settings.r2_bucket_name, storage_key, str(target))
            return target
        raise FileNotFoundError(f"Không tìm thấy file âm thanh: {storage_key}")

    def delete(self, storage_key: str) -> None:
        if self.use_r2 and self._s3 is not None:
            self._s3.delete_object(Bucket=self.settings.r2_bucket_name, Key=storage_key)
        target = self.local_path_for(storage_key)
        if target.exists():
            target.unlink()

    def get_signed_url(self, storage_key: str, expires_in: int = 3600) -> str:
        if self.use_r2 and self._s3 is not None:
            return self._s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.settings.r2_bucket_name, "Key": storage_key},
                ExpiresIn=expires_in,
            )
        sig, exp = create_signed_media_token(storage_key, expires_in=expires_in)
        return f"{self.settings.backend_url}/api/media/stream?key={storage_key}&sig={sig}&exp={exp}"

    def total_local_bytes(self) -> int:
        root = self.settings.storage_path
        if not root.exists():
            return 0
        return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
