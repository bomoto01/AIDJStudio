"""Cloud-first AI adapters (Free-first: Hugging Face Inference, Cloud GPU Worker, Gemini Free)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from app.core.config import Settings, get_settings


class CloudStemAdapter:
    """Adapter for cloud-based 4-stem separation (Vocal, Drums, Bass, Other)."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()

    def is_configured(self) -> bool:
        return self.settings.cloud_stem_configured

    def status_report(self) -> dict[str, Any]:
        if self.settings.cloud_gpu_worker_url:
            return {
                "status": "IMPLEMENTED",
                "provider": "External Cloud GPU Worker (Demucs v4)",
                "endpoint": self.settings.cloud_gpu_worker_url,
            }
        if self.settings.hf_api_token:
            return {
                "status": "PARTIALLY_IMPLEMENTED",
                "provider": "Hugging Face Inference API",
                "detail": "HF_API_TOKEN đã cấu hình; kiểm tra model endpoint hỗ trợ Demucs.",
            }
        return {
            "status": "PENDING_CONFIGURATION",
            "provider": "Cloud Demucs Adapter",
            "detail": (
                "Chưa cấu hình CLOUD_GPU_WORKER_URL hoặc HF_API_TOKEN. "
                "Theo chính sách Cloud-first & Free-first, hệ thống không chạy Demucs nặng trên máy cá nhân "
                "và không tạo stem giả."
            ),
            "required_env": ["CLOUD_GPU_WORKER_URL (khuyến nghị Colab/HF Space miễn phí)", "hoặc HF_API_TOKEN"],
        }

    async def separate_stems(self, audio_path: Path, track_id: str, model: str = "htdemucs") -> dict[str, Any]:
        """Dispatch stem separation to configured Cloud Worker."""
        if not self.is_configured():
            return {
                "ok": False,
                "status": "pending_configuration",
                "message": self.status_report()["detail"],
                "stems": [],
            }

        if self.settings.cloud_gpu_worker_url:
            headers = {}
            if self.settings.cloud_gpu_worker_token:
                headers["Authorization"] = f"Bearer {self.settings.cloud_gpu_worker_token}"
            try:
                async with httpx.AsyncClient(timeout=self.settings.job_timeout_seconds) as client:
                    with audio_path.open("rb") as fh:
                        resp = await client.post(
                            f"{self.settings.cloud_gpu_worker_url.rstrip('/')}/separate",
                            headers=headers,
                            files={"file": (audio_path.name, fh, "application/octet-stream")},
                            data={"track_id": track_id, "model": model},
                        )
                    resp.raise_for_status()
                    return {"ok": True, "status": "completed", "data": resp.json()}
            except httpx.TimeoutException:
                return {
                    "ok": False,
                    "status": "timeout",
                    "message": "Cloud Stem Worker quá thời gian chờ. Nếu dùng Colab, hãy thử lại lần 2 sau khi model đã tải xong.",
                    "stems": [],
                }
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code
                msg = (
                    "Cloudflare Tunnel hết thời gian chờ 100s (524) khi tách bài dài hoặc tải model lần đầu. Hãy thử bấm tách lại lần nữa (model đã cache sẵn sẽ nhanh hơn)."
                    if code == 524
                    else f"Cloud Stem Worker trả lỗi HTTP {code}."
                )
                return {"ok": False, "status": "error", "message": msg, "stems": []}
            except httpx.HTTPError as exc:
                return {"ok": False, "status": "unavailable", "message": f"Không kết nối được Cloud Stem Worker: {exc}", "stems": []}

        return {
            "ok": False,
            "status": "pending_configuration",
            "message": "Hugging Face Inference miễn phí không lưu trữ model Demucs mặc định; hãy trỏ CLOUD_GPU_WORKER_URL tới Hugging Face Space hoặc Colab miễn phí.",
            "stems": [],
        }
