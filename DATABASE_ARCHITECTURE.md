# DATABASE ARCHITECTURE — AI DJ STUDIO

## Tổng Quan
- **Production Database**: Supabase PostgreSQL (Session Pooler IPv4, `psycopg` v3, `pool_size=5`, `max_overflow=10`).
- **Dev/Test Fallback**: SQLite (`sqlite:///./aidjstudio.db`), giữ nguyên làm bản tham chiếu dev.
- **Primary Keys**: `String(36)` (`VARCHAR(36)` trên PostgreSQL) trên toàn bộ 20 bảng.
- **Chuẩn hóa kiểu dữ liệu**:
  - `BigInteger` (`BIGINT`) cho `source_tracks.file_size_bytes`, `stems.file_size_bytes`, `sample_assets.file_size_bytes`, `export_files.file_size_bytes`, `usage_logs.bytes_delta`.
  - `JSON().with_variant(JSONB(), "postgresql")` (`JSONType`) cho mọi cột JSON (`editor_state`, `mixer_state`, `waveform_peaks`, `chords`, `beats`, `payload`, `result`, `structured_actions`, v.v.).

## Danh Sách 20 Bảng
1. `profiles` — Chủ sở hữu (`id`, `email` unique, `role='owner'`).
2. `projects` — Dự án remix (`owner_id` FK, `genre`, `target_bpm`, `target_key`, `editor_state`, `mixer_state`).
3. `source_tracks` — Metadata file nhạc gốc trên B2/R2/Local (`project_id` FK, `storage_key` unique, `file_size_bytes` BIGINT).
4. `audio_analysis` — Kết quả phân tích MIR (`track_id` FK, `bpm`, `musical_key`, `chords` JSONB, `loudness_lufs`).
5. `song_structure_segments` — Phân đoạn cấu trúc bài hát (`analysis_id` FK, `label`, `start_time`, `end_time`).
6. `beat_maps` — Beats, downbeats, bars, phrases (`analysis_id` FK).
7. `stems` — Đường dẫn stem trên cloud (`track_id` FK, `stem_type`, `file_size_bytes` BIGINT).
8. `asset_licenses` — Bản quyền sample (`spdx_id`, `commercial_allowed`).
9. `beat_library` — Thư viện mẫu âm thanh (`category`, `genre`, `bpm`, `musical_key`, `license_id` FK).
10. `sample_assets` — MIDI/WAV do AI Generator tạo (`project_id` FK, `midi_data` JSONB, `file_size_bytes` BIGINT).
11. `remix_versions` — Phiên bản remix (`project_id` FK, `source_track_id` FK, `waveform_peaks` JSONB, `config` JSONB).
12. `remix_tracks` — Track thành phần trong remix (`remix_version_id` FK, `effects` JSONB, `clips` JSONB).
13. `arrangement_sections` — Cấu trúc arrangement (`remix_version_id` FK).
14. `audio_jobs` — Hàng đợi tác vụ bất đồng bộ (`status`, `progress`, `idempotency_key` unique, `started_at`, `completed_at`).
15. `project_versions` — Snapshot lịch sử dự án (`project_id` FK, unique `(project_id, version_number)`).
16. `app_settings` — Cấu hình ứng dụng & Reference Style Profiles (`key` unique, `value` JSONB).
17. `usage_logs` — Nhật ký dung lượng (`bytes_delta` BIGINT, `meta` JSONB).
18. `export_files` — Metadata file export trên B2 (`project_id` FK, `file_size_bytes` BIGINT).
19. `assistant_conversations` — Phiên hội thoại AI Producer Assistant (`user_id` FK, `project_id` FK, `title`, `status`).
20. `assistant_messages` — Tin nhắn & structured actions đã lưu (`conversation_id` FK, `role`, `content`, `model_name`, `structured_actions` JSONB).
