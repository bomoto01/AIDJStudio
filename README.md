# AI DJ STUDIO

Website cá nhân tích hợp AI chuyên nghiệp để phân tích, sản xuất, phối lại (Vinahouse, Việt Remix, EDM, House, Techno, Trance, Future Bass) và xuất nhạc DJ/Remix theo kiến trúc **Cloud-first & Free-first**.

## Tính Năng Chính

- **Xác Thực Owner-Only**: Đăng nhập bảo mật bằng JWT, chỉ chủ sở hữu truy cập Studio.
- **Audio Import & Waveform**: Hỗ trợ MP3, WAV, FLAC; trích xuất metadata thực tế (duration, sample rate, channels, waveform peaks), phát qua Signed URL.
- **AI Music Analysis & Structure**: Phân tích BPM, Key/Scale, Beat Grid, Downbeat, Bar, Phrase, Hợp âm, Mood, Energy, Loudness LUFS, Peak dB và cấu trúc bài hát (Intro, Verse, Pre-Chorus, Chorus, Bridge, Drop, Outro).
- **Cloud Stem Separation Adapter**: Chuẩn bị sẵn adapter tách Vocal, Drums, Bass, Other qua Cloud GPU Worker / Hugging Face (trạng thái `PENDING_CONFIGURATION` nếu chưa cấu hình token, không chạy nặng trên máy cá nhân).
- **Beat & Sound Library**: Thư viện mẫu âm thanh (Kick, Snare, Clap, Hi-hat, Bass, Supersaw, Lead, Riser, Impact...) kèm bộ lọc BPM, Key, Genre, Mood, Energy và License.
- **AI Music Generator**: Tạo MIDI và tổng hợp âm thanh WAV thực tế (Drum Pattern, Bassline, Melody, Chord Progression, Arpeggio, Full Beat) không cần API trả phí.
- **AI Remix Producer**: Tạo Arrangement (`Intro → Build-up → Drop 1 → Break → Drop 2 → Outro`) và render bản phối thực tế theo nhiều thể loại.
- **Multi-track Editor & DJ Mixer 2 Deck**: Chỉnh sửa non-destructive (Split, Duplicate, Delete, Mute, Solo, Volume, Pan, Undo/Redo) và DJ Mixer 2 Deck (Crossfader, EQ 3 băng tần, Pitch, Sync BPM, Cue, Loop).
- **Vietnamese AI Producer Assistant**: Hiểu lệnh tiếng Việt qua Structured Actions có kiểm duyệt trước khi thực thi.
- **Mixing, Mastering & Smart Export**: Đánh giá Loudness/Peak/Clipping và Export MP3 320kbps / WAV 16-24bit qua FFmpeg.

## Hướng Dẫn Cài Đặt & Chạy Local

### Yêu cầu hệ thống
- Node.js >= 20
- Python 3.12
- FFmpeg trên PATH

### 1. Backend (FastAPI + Audio Engine)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy ..\.env.example .env
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend (Next.js)
```powershell
cd frontend
npm install
npm run dev
```

Mở trình duyệt tại `http://localhost:3000` và đăng nhập bằng tài khoản cấu hình trong `.env` (mặc định dev: `owner@aidjstudio.local` / `aidjstudio2026`).
