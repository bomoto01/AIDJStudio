# Kiến Trúc Hệ Thống — AI DJ STUDIO

## Tổng Quan Cloud-First & Free-First

```
[Browser (Next.js 15 + React + Tailwind + Zustand + Web Audio)]
        |  HTTPS REST + Signed Media URLs
        v
[Backend API (FastAPI + Pydantic v2 + SQLAlchemy 2.0)]
   |-- Auth & Security (Owner-Only JWT, HMAC Signed URLs)
   |-- Audio Engine (Librosa MIR + SciPy + Mido + FFmpeg CLI)
   |-- AI Assistant (Vietnamese Structured Action Parser / Gemini Free)
   |-- Cloud Stem Adapter (Cloudflare/HF/Colab Worker - PENDING_CONFIGURATION nếu chưa có GPU URL)
        |
        +---> [Database: Supabase PostgreSQL (Prod) / SQLite (Dev)]
        +---> [Storage: Cloudflare R2 Free 10GB (Prod) / Local Signed Storage (Dev)]
```

## Phân Chia Trách Nhiệm
- **Client (Browser)**: UI tiếng Việt, Waveform, Multi-track timeline, Dual-deck DJ Mixer playback, gửi yêu cầu API. Không chạy model AI nặng trên trình duyệt.
- **Backend / Cloud**: Phân tích nhạc, tổng hợp MIDI/WAV, render Remix, Mastering, Export MP3/WAV, quản lý job và lưu trữ.
