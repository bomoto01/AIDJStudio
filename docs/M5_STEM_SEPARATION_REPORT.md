# M5 STEM SEPARATION REPORT — AI DJ STUDIO

- **Kiến trúc**: Cloud-first thông qua `CloudStemAdapter` ([cloud_ai.py](file:///d:/Project/AIDJStudio/backend/app/services/cloud_ai.py)) và `DefaultAudioProcessingProvider` ([audio_provider.py](file:///d:/Project/AIDJStudio/backend/app/services/audio_provider.py)).
- **Database (`0004_m5_analysis_stems`)**: Bổ sung `model_name`, `processing_duration_seconds`, `error_message`, `completed_at` vào bảng `stems`.
- **Trạng thái hiện tại**: `not_configured` / `PENDING_CONFIGURATION` (vì chưa cấu hình `CLOUD_GPU_WORKER_URL`). Hệ thống **không** giả lập 4 stem và **không** chạy Demucs nặng trên máy cá nhân.
- **UI**: Tab *Tách Stem* hiển thị trạng thái adapter rõ ràng và sẵn sàng phát 4 stems (`vocal`, `drums`, `bass`, `other`) khi có worker GPU.
