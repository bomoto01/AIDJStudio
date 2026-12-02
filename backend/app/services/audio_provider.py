"""Cloud Audio Processing Provider abstraction (Local Dev / Cloud CPU / GPU / Unavailable)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.services.audio_engine import (
    analyze_audio_file,
    render_multitrack_timeline,
    render_remix_audio,
    run_ffmpeg_master_and_export,
)
from app.services.cloud_ai import CloudStemAdapter


class AudioProcessingProvider(ABC):
    """Unified interface for audio DSP and AI processing across local and cloud workers."""

    @abstractmethod
    def analyze_audio(self, file_path: Path) -> dict[str, Any]: ...

    @abstractmethod
    async def separate_stems(self, file_path: Path, track_id: str) -> dict[str, Any]: ...

    @abstractmethod
    def render_remix(self, **kwargs: Any) -> dict[str, Any]: ...

    @abstractmethod
    def master_audio(self, **kwargs: Any) -> dict[str, Any]: ...

    @abstractmethod
    def export_audio(self, **kwargs: Any) -> dict[str, Any]: ...

    @abstractmethod
    def render_timeline(self, clips: list[dict[str, Any]], output_path: Path, out_format: str) -> dict[str, Any]: ...


class DefaultAudioProcessingProvider(AudioProcessingProvider):
    """Hybrid provider: FFmpeg/Librosa DSP locally/cloud-CPU + CloudStemAdapter for GPU stems."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.stem_adapter = CloudStemAdapter(self.settings)

    @property
    def execution_mode(self) -> str:
        return "cloud_cpu" if self.settings.app_env == "production" else "local_dev"

    def analyze_audio(self, file_path: Path) -> dict[str, Any]:
        return analyze_audio_file(file_path)

    async def separate_stems(self, file_path: Path, track_id: str) -> dict[str, Any]:
        if not self.stem_adapter.is_configured():
            return {
                "ok": False,
                "status": "not_configured",
                "mode": "unavailable",
                "reason": "CLOUD_GPU_WORKER_URL chưa được cấu hình. Không chạy Demucs nặng trên máy cá nhân.",
                "stems": [],
            }
        return await self.stem_adapter.separate_stems(file_path, track_id)

    def render_remix(self, **kwargs: Any) -> dict[str, Any]:
        return render_remix_audio(**kwargs)

    def master_audio(self, **kwargs: Any) -> dict[str, Any]:
        return run_ffmpeg_master_and_export(**kwargs)

    def export_audio(self, **kwargs: Any) -> dict[str, Any]:
        return run_ffmpeg_master_and_export(**kwargs)

    def render_timeline(self, clips: list[dict[str, Any]], output_path: Path, out_format: str) -> dict[str, Any]:
        return render_multitrack_timeline(clips=clips, output_path=output_path, out_format=out_format)
