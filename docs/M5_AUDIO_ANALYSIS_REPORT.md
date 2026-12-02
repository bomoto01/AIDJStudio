# M5 AUDIO ANALYSIS REPORT — AI DJ STUDIO

- **Thư viện**: `librosa 0.10.2.post1` (ISC), `soundfile 0.13.0` (BSD-3-Clause), `scipy 1.15.0` (BSD-3-Clause), `numpy 2.1.3` (BSD-3-Clause).
- **Tính năng M5**:
  - `analyze_audio_file()` ([audio_engine.py](file:///d:/Project/AIDJStudio/backend/app/services/audio_engine.py)): trích xuất `bpm`, `bpm_confidence`, `musical_key` (trả `"Unknown"` nếu độ tin cậy `< 0.20`), `key_confidence`, `energy_curve` (64 điểm), `silence_sections`, `bit_depth`, `loudness_lufs`, `peak_db`, `beat_map`, `segments`.
  - **Alembic `0004_m5_analysis_stems`**: thêm `bpm_confidence`, `key_confidence`, `beat_offset_seconds`, `is_bpm_manual`, `is_key_manual`, `analysis_meta` vào `audio_analysis`.
  - **API ([analysis.py](file:///d:/Project/AIDJStudio/backend/app/api/analysis.py))**:
    - `POST /api/analysis/analyze/{track_id}?force=false` (bỏ qua phân tích lại nếu đã có kết quả hợp lệ).
    - `POST /api/analysis/{track_id}/async` (gửi job cho Standalone Worker).
    - `PATCH /api/analysis/{track_id}` (chỉnh sửa BPM, Key, Beat Offset thủ công mà không mất `auto_bpm`/`auto_key`).
    - `GET /api/analysis/{track_id}/waveform?zoom=1..6` (trả về waveform peaks theo mức zoom).
