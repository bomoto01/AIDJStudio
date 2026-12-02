# Thiết Kế Cơ Sở Dữ Liệu — AI DJ STUDIO

Migration PostgreSQL/Supabase đầy đủ nằm tại [0001_initial_schema.sql](file:///d:/Project/AIDJStudio/supabase/migrations/0001_initial_schema.sql) và ORM models tại [entities.py](file:///d:/Project/AIDJStudio/backend/app/models/entities.py).

## Danh Sách 18 Bảng
1. `profiles` — Hồ sơ chủ sở hữu Studio.
2. `projects` — Dự án remix (genre, target_bpm, target_key, editor_state, mixer_state).
3. `source_tracks` — Metadata nhạc gốc (không lưu binary audio trong DB).
4. `audio_analysis` — Kết quả BPM, Key, Energy, Mood, Chords, Loudness, Peak.
5. `song_structure_segments` — Phân đoạn Intro, Verse, Pre-Chorus, Chorus, Bridge, Drop, Outro.
6. `beat_maps` — Danh sách beats, downbeats, bars, phrases.
7. `stems` — Đường dẫn stem (vocal, drums, bass, other) trên Cloud Storage.
8. `asset_licenses` — Thông tin bản quyền mẫu âm thanh (CC0, MIT).
9. `beat_library` — Thư viện Kick, Snare, Bass, Lead, FX kèm bộ lọc.
10. `sample_assets` — MIDI và WAV được tạo bởi AI Music Generator.
11. `remix_versions` — Các phiên bản Remix và cấu hình riêng.
12. `remix_tracks` — Các track thành phần trong mỗi bản Remix.
13. `arrangement_sections` — Cấu trúc Arrangement của bản Remix.
14. `audio_jobs` — Hàng đợi tác vụ bất đồng bộ (pending, queued, processing, completed, failed, cancelled).
15. `project_versions` — Lịch sử snapshot để Rollback.
16. `app_settings` — Cấu hình ứng dụng.
17. `usage_logs` — Nhật ký sử dụng tài nguyên & dung lượng.
18. `export_files` — Danh sách file MP3/WAV đã xuất.

Tất cả các bảng sở hữu dữ liệu đều bật **Row Level Security (RLS)** với chính sách `owner_only_*`.
