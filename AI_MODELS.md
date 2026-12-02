# AI Models & Cloud Adapters — AI DJ STUDIO

## Nguyên Tắc Free-First & Cloud-First
Không tự ý dùng API trả phí và không chạy model AI nặng trên máy cá nhân.

| Chức Năng | Công Nghệ / Model | Trạng Thái | Yêu Cầu Cấu Hình |
| :--- | :--- | :--- | :--- |
| Phân tích BPM, Key, Beat, Structure | Librosa + SciPy MIR | `IMPLEMENTED` | Không cần API key |
| Tạo MIDI, Beat, Bass, Melody | Mido + DSP Synthesizer | `IMPLEMENTED` | Không cần API key |
| AI Remix Producer & Mastering | DSP Arrangement + FFmpeg | `IMPLEMENTED` | FFmpeg trên server |
| AI Producer Assistant (Tiếng Việt) | Structured Action Parser + Gemini Free Adapter | `IMPLEMENTED` | Tùy chọn `GEMINI_API_KEY` |
| Tách Stem (Vocal/Drums/Bass/Other) | Demucs v4 (`htdemucs`, MIT) | `PENDING_CONFIGURATION` | Cần `CLOUD_GPU_WORKER_URL` (Colab/HF Space T4 miễn phí) hoặc `HF_API_TOKEN` |
