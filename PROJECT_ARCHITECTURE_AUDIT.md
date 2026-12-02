# PROJECT ARCHITECTURE AUDIT — AI DJ STUDIO (M3 Phase 0)

**Ngày kiểm tra**: 2026-12-03  
**Repository**: `https://github.com/bomoto01/AIDJStudio.git`  
**Branch**: `main` | **HEAD Commit**: `6344809` (`feat: integrate Gemini API into AI Producer Assistant`)  
**Working Tree**: Có 1 file chưa commit là `frontend/tsconfig.tsbuildinfo` (được giữ nguyên, không chỉnh sửa).

---

## 1. Current Architecture

```
[Next.js 15 + React 19 + TypeScript + Tailwind (SynthWave Pink UI)]
   |-- Zustand (studioStore.ts) + TanStack Query + Web Audio API (DjMixerPanel.tsx)
        |  HTTPS REST + JWT Bearer
        v
[FastAPI Backend (Python 3.12 + SQLAlchemy 2.0 + Pydantic v2)]
   |-- Auth (Owner-Only JWT, bcrypt, HMAC Signed URLs)
   |-- Audio Engine (Librosa MIR, SciPy, SoundFile, Mido, FFmpeg CLI)
   |-- AI Assistant (Gemini 3.8 Flash via x-goog-api-key + Deterministic Fallback)
   |-- StorageService (Backblaze B2 S3 presigned PUT/GET, R2, Local) + QuotaGuard (8GB/6GB/100MB/2 conc)
   |-- Async Jobs (asyncio.create_task + DB AudioJob table)
        |
        +---> [Database: Supabase PostgreSQL (Session Pooler IPv4) / SQLite fallback]
        +---> [Object Storage: Backblaze B2 Private Bucket `aidjstudio-media-2026`]
```

---

## 2. Existing Features (Đã Kiểm Chứng Hoạt Động Thực Tế)

| Module | Trạng Thái | Chi Tiết |
| :--- | :--- | :--- |
| **Owner-Only Auth** | `IMPLEMENTED` | `POST /api/auth/login`, `GET /api/auth/me`, JWT HS256. |
| **Project Management** | `IMPLEMENTED` | CRUD, Duplicate, Archive, Version Snapshots, Rollback, Backup JSON. |
| **Audio Import** | `IMPLEMENTED` | Upload MP3/WAV/FLAC (magic bytes + anti-duplicate `409`), Direct URL, Song Name Search (iTunes 30s preview), Harmonic/BPM Match. |
| **Backblaze B2 Storage** | `IMPLEMENTED` | Presigned PUT/GET, Range `206`, Delete, Quota Guard (`8GB`/`6GB`/`100MB`/`2 concurrent`, fail-closed `503`), Strict Provider Mode. |
| **AI Music Analysis** | `IMPLEMENTED` | Librosa BPM, Key/Scale, Beat Grid, Chords, Energy, Mood, Loudness LUFS, Peak dB, Structure Segments. |
| **MIDI & Beat Generator** | `IMPLEMENTED` | `mido` + DSP WAV synthesis (Drum, Bass, Melody, Chord, Arp, Full Beat). |
| **AI Remix Producer** | `IMPLEMENTED` | 1-Click Auto-Remix, Reference Style DNA Learning & Apply, 6-section Arrangement, Vocal Stem integration (hoặc High-Pass 250Hz fallback). |
| **Multi-Track Editor** | `IMPLEMENTED` | Split, Duplicate, Delete, Mute, Solo, Volume, Pan, Fade In/Out, Undo/Redo, Async FFmpeg `filter_complex` Render (`MP3`/`WAV`) lên B2. |
| **DJ Mixer 2 Deck** | `IMPLEMENTED` | Serato-style Dual Deck, Parallel Stacked Waveforms, Jog Wheels, 8 Hot Cues, Web Audio API (3-band EQ, LPF/HPF Filter, Echo, Gain, Crossfader, Pitch, Sync BPM). |
| **Gemini AI Assistant** | `IMPLEMENTED` | Tiếng Việt tự nhiên → `gemini-3.8-flash` (`x-goog-api-key`, retry `429/500/503`, `ALLOWED_ACTIONS`, deterministic fallback). |
| **Mixing & Mastering** | `IMPLEMENTED` | FFmpeg `loudnorm`, `equalizer`, `alimiter`, A/B comparison, Smart Export MP3 320kbps / WAV 16-24bit. |
| **Cloud Stem Separation** | `PENDING_CONFIGURATION` | Adapter `CloudStemAdapter` sẵn sàng; cần `CLOUD_GPU_WORKER_URL` (không chạy Demucs nặng trên máy cá nhân). |

---

## 3. Technical Debt

1. **Chưa khởi tạo Alembic (`backend/alembic/` chưa tồn tại)**: Hiện dùng `Base.metadata.create_all(bind=engine)` trong `lifespan()`, chưa có versioned migrations (`upgrade`/`downgrade`).
2. **File quá lớn**:
   - `frontend/src/app/studio/[id]/page.tsx` (~950 dòng) gom 10 tab vào 1 component.
   - `backend/app/services/audio_engine.py` (~650 dòng) gom MIR, MIDI, Remix, Mastering và Multi-track render vào 1 file.
3. **Thiếu Repository Layer**: Các router (`tracks.py`, `projects.py`, `remix.py`...) truy vấn SQLAlchemy `db.query(...)` trực tiếp.
4. **Job Recovery & Worker tách biệt**: `asyncio.create_task` chạy chung process với FastAPI; nếu server restart giữa chừng, job ở trạng thái `processing` không tự khôi phục thành `failed`/`queued`.
5. **Quota Reservation In-Memory**: `StorageQuotaGuard._reservations` lưu trong RAM process đơn, chưa đồng bộ nếu scale nhiều worker.
6. **Chưa lưu lịch sử chat AI Assistant**: Hội thoại trong `AiAssistantPanel.tsx` chỉ lưu ở React state.

---

## 4. Security & Performance Risks

### Security Risks
- **Dev defaults trong `.env.example` / `config.py`**: `JWT_SECRET` và `OWNER_PASSWORD` có giá trị mặc định cho dev; cần validator chặn khởi động ở `APP_ENV=production` nếu chưa đổi.
- **Thiếu `/health/database` và `/health/storage`**: Hiện chỉ có `/health` cơ bản.
- **Thiếu rate limiting trên `/api/auth/login` và `/api/assistant/chat`**.
- **Magic bytes & path traversal**: Đã xử lý tốt ở `tracks.py` và `storage.py`, cần duy trì.

### Performance Risks
- `audio_engine.py` tải toàn bộ file vào RAM (`librosa.load`, `sf.write`) — chấp nhận được với giới hạn `100 MB`, nhưng cần `gc.collect()` hoặc giải phóng array lớn sau render.
- `StorageService.get_actual_usage_bytes()` duyệt `list_objects_v2` mỗi lần upload — khi bucket có hàng nghìn object nên cache ngắn (5–10 giây) kèm invalidation.
- `StudioWorkspacePage` cần tách component theo từng tab để giảm bundle size và re-render.

---

## 5. Missing Features (Theo Mục Tiêu Nâng Cấp M3–M8)
- **M3 (Phase 1)**: Alembic migrations chính thức, chuẩn hóa kiểu dữ liệu PostgreSQL (`BigInteger`, `JSONB`), đồng bộ dữ liệu SQLite → Supabase (nếu cần), `assistant_conversations` / `assistant_messages`.
- **M4 (Phase 2–4)**: `/health/database`, `/health/storage`, reconciliation orphan objects trên B2, PostgreSQL-backed job worker tách biệt + startup recovery.
- **M5 (Phase 5–7)**: Context-aware AI Assistant (biết tracks/analysis/jobs hiện tại), lưu lịch sử hội thoại, tinh chỉnh Beat Grid Sync trên DJ Mixer.
- **M6–M8 (Phase 8–14)**: Tách module `audio_engine/`, tách component `studio/[id]`, Docker/Deployment configs, Playwright E2E tests.

---

## 6. Proposed Architecture & Upgrade Roadmap
- **M3 (Tiếp theo — chờ duyệt)**: Chuẩn hóa Alembic + Supabase PostgreSQL (`BigInteger`, `JSONB`, index, persistence tests, script backup & migrate từ SQLite không mất dữ liệu).
- **M4**: Storage reconciliation + `/health/database` & `/health/storage` + PostgreSQL job worker & startup recovery.
- **M5**: Context-aware Gemini Assistant + Beat-grid sync + Audio Engine modularization.
- **M6–M8**: Studio UI refactoring, Security hardening (production startup checks, rate limiting), Docker & Cloud Deployment, Playwright E2E.
