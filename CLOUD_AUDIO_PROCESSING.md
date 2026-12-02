# CLOUD AUDIO PROCESSING — AI DJ STUDIO (M4)

## `AudioProcessingProvider` ([audio_provider.py](file:///d:/Project/AIDJStudio/backend/app/services/audio_provider.py))
- `analyze_audio`, `render_remix`, `master_audio`, `export_audio`, `render_timeline`: chạy qua Librosa/SciPy/Mido/FFmpeg (`local_dev` hoặc `cloud_cpu`).
- `separate_stems`: ủy quyền cho `CloudStemAdapter`. Nếu chưa cấu hình `CLOUD_GPU_WORKER_URL`, trả về `status: "not_configured"`, `mode: "unavailable"` và **không** giả lập kết quả hoặc chạy Demucs nặng trên máy cá nhân.
