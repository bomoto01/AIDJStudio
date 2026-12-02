"""Application configuration and capability status registry."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


CapabilityState = Literal[
    "IMPLEMENTED",
    "PARTIALLY_IMPLEMENTED",
    "PENDING_CONFIGURATION",
    "UNAVAILABLE",
]


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    app_name: str = Field(default="AI DJ STUDIO", alias="APP_NAME")
    frontend_url: str = Field(default="http://localhost:3000", alias="FRONTEND_URL")
    backend_url: str = Field(default="http://localhost:8000", alias="BACKEND_URL")

    # Owner-only auth
    jwt_secret: str = Field(
        default="dev-only-insecure-secret-change-in-production-64-chars-minimum",
        alias="JWT_SECRET",
    )
    owner_email: str = Field(default="owner@aidjstudio.local", alias="OWNER_EMAIL")
    owner_password: str = Field(default="aidjstudio2026", alias="OWNER_PASSWORD")
    jwt_expire_minutes: int = Field(default=1440, alias="JWT_EXPIRE_MINUTES")

    # Database
    database_url: str = Field(default="sqlite:///./aidjstudio.db", alias="DATABASE_URL")
    supabase_database_url: str = Field(default="", alias="SUPABASE_DATABASE_URL")

    @property
    def active_database_url(self) -> str:
        return self.supabase_database_url.strip() or self.database_url

    # Storage
    storage_provider: Literal["local", "r2", "b2", "s3"] = Field(default="local", alias="STORAGE_PROVIDER")
    local_storage_dir: str = Field(default="./storage", alias="LOCAL_STORAGE_DIR")
    s3_endpoint_url: str = Field(default="", alias="S3_ENDPOINT_URL")
    s3_region: str = Field(default="auto", alias="S3_REGION")
    s3_access_key_id: str = Field(default="", alias="S3_ACCESS_KEY_ID")
    s3_secret_access_key: str = Field(default="", alias="S3_SECRET_ACCESS_KEY")
    s3_bucket_name: str = Field(default="aidjstudio-media", alias="S3_BUCKET_NAME")
    r2_account_id: str = Field(default="", alias="R2_ACCOUNT_ID")
    r2_access_key_id: str = Field(default="", alias="R2_ACCESS_KEY_ID")
    r2_secret_access_key: str = Field(default="", alias="R2_SECRET_ACCESS_KEY")
    r2_bucket_name: str = Field(default="aidjstudio-media", alias="R2_BUCKET_NAME")
    r2_public_url: str = Field(default="", alias="R2_PUBLIC_URL")

    # Cloud AI Adapters (Free-first)
    hf_api_token: str = Field(default="", alias="HF_API_TOKEN")
    cloud_gpu_worker_url: str = Field(default="", alias="CLOUD_GPU_WORKER_URL")
    cloud_gpu_worker_token: str = Field(default="", alias="CLOUD_GPU_WORKER_TOKEN")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")

    # Quotas & Limits
    max_upload_mb: int = Field(default=100, alias="MAX_UPLOAD_MB")
    max_cloud_storage_mb: int = Field(default=9500, alias="MAX_CLOUD_STORAGE_MB")
    job_timeout_seconds: int = Field(default=300, alias="JOB_TIMEOUT_SECONDS")

    @property
    def storage_path(self) -> Path:
        path = Path(self.local_storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def r2_configured(self) -> bool:
        return bool(
            self.r2_account_id
            and self.r2_access_key_id
            and self.r2_secret_access_key
            and self.r2_bucket_name
        )

    @property
    def s3_configured(self) -> bool:
        return bool(
            self.s3_endpoint_url
            and self.s3_access_key_id
            and self.s3_secret_access_key
            and self.s3_bucket_name
        )

    @property
    def cloud_storage_configured(self) -> bool:
        return (self.storage_provider in {"b2", "s3"} and self.s3_configured) or (
            self.storage_provider == "r2" and self.r2_configured
        )

    @property
    def cloud_stem_configured(self) -> bool:
        return bool(self.cloud_gpu_worker_url or self.hf_api_token)

    @property
    def cloud_llm_configured(self) -> bool:
        return bool(self.gemini_api_key or self.hf_api_token)

    def get_capabilities(self) -> dict[str, dict[str, str]]:
        """Return honest runtime capability matrix for every subsystem."""
        return {
            "auth": {
                "status": "IMPLEMENTED",
                "provider": "Owner-Only JWT",
                "detail": "Xác thực chủ sở hữu hoạt động đầy đủ.",
            },
            "storage": {
                "status": "IMPLEMENTED" if (self.storage_provider == "local" or self.cloud_storage_configured) else "PENDING_CONFIGURATION",
                "provider": (
                    "Backblaze B2 (S3)" if (self.storage_provider in {"b2", "s3"} and self.s3_configured)
                    else ("Cloudflare R2" if (self.storage_provider == "r2" and self.r2_configured) else "Local Signed Storage (Dev)")
                ),
                "detail": (
                    f"Cloud Storage ({self.storage_provider.upper()}) đã kết nối."
                    if self.cloud_storage_configured
                    else "Đang dùng Local Storage adapter; cấu hình S3_*/R2_* để dùng Backblaze B2 hoặc Cloudflare R2."
                ),
            },
            "music_analysis": {
                "status": "IMPLEMENTED",
                "provider": "Librosa + SciPy DSP",
                "detail": "Phân tích BPM, Key, Beat Grid, Chord, Mood, Energy và Song Structure thực tế.",
            },
            "stem_separation": {
                "status": "IMPLEMENTED" if self.cloud_stem_configured else "PENDING_CONFIGURATION",
                "provider": "Cloud Demucs Adapter (HF / Cloud GPU Worker)",
                "detail": (
                    "Đã kết nối Cloud Stem Worker."
                    if self.cloud_stem_configured
                    else "Chưa cấu hình HF_API_TOKEN hoặc CLOUD_GPU_WORKER_URL. Không chạy Demucs nặng trên máy cá nhân."
                ),
            },
            "music_generator": {
                "status": "IMPLEMENTED",
                "provider": "Mido + DSP Synthesizer + FFmpeg",
                "detail": "Tạo MIDI, Drum Pattern, Bassline, Melody và render WAV thực tế không cần API trả phí.",
            },
            "remix_producer": {
                "status": "IMPLEMENTED",
                "provider": "DSP Arrangement & FFmpeg Mixing Engine",
                "detail": "Tạo Arrangement và render bản phối Vinahouse/EDM/House/Techno/Trance thực tế.",
            },
            "mastering_export": {
                "status": "IMPLEMENTED",
                "provider": "FFmpeg Loudnorm + Limiter + MP3/WAV Encoder",
                "detail": "Đánh giá Loudness/Peak/Clipping và Export MP3 320kbps / WAV 16-24bit thực tế.",
            },
            "ai_assistant": {
                "status": "IMPLEMENTED",
                "provider": "Gemini Free / HF LLM + Vietnamese Structured Action Engine",
                "detail": (
                    "Đang kết nối Cloud LLM + Structured Action Validator."
                    if self.cloud_llm_configured
                    else "Đang dùng bộ phân tích lệnh tiếng Việt nội bộ (Deterministic Structured Actions); thêm GEMINI_API_KEY để mở rộng hội thoại tự nhiên."
                ),
            },
        }


    def validate_production_config(self) -> list[str]:
        """Validate required configuration on startup; returns list of security/config warnings."""
        warnings: list[str] = []
        if self.jwt_secret.startswith("dev-only-"):
            warnings.append("JWT_SECRET đang dùng giá trị mặc định dev.")
        if self.owner_password == "aidjstudio2026":
            warnings.append("OWNER_PASSWORD đang dùng mật khẩu mặc định dev.")
        if self.app_env.lower() == "production":
            if warnings:
                raise RuntimeError("Cấu hình production không an toàn: " + "; ".join(warnings))
            if "sqlite" in self.active_database_url.lower():
                raise RuntimeError("Không thể dùng SQLite trong môi trường production.")
            if self.storage_provider != "local" and not self.cloud_storage_configured:
                raise RuntimeError("STORAGE_PROVIDER cloud được bật nhưng thiếu credentials.")
        return warnings


@lru_cache
def get_settings() -> Settings:
    return Settings()
