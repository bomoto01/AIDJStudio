# M7 Full Regression Test Report

**Date:** 2026-12-03  
**Branch:** `main`  

## 1. Backend Regression Suite (`pytest -v`)
- **Command:** `.\.venv\Scripts\pytest.exe -v`
- **Result:** **31 passed, 0 failed** (`142.22s`)
- **Coverage across M1–M7:**
  - M1–M2 (`test_api_and_audio.py`, `test_b2_production.py`): **5 passed** (Health, Auth, QuotaGuard, Strict Provider, Real B2 E2E)
  - Gemini AI (`test_gemini_assistant.py`): **8 passed** (Valid action, Malformed JSON, Disallowed action, Retry/Fallback)
  - M3 (`test_supabase_m3.py`): **3 passed** (PostgreSQL Health, SQLite compat, BigInteger/JSONB/Persistence)
  - M4 (`test_m4_worker_and_hardening.py`): **5 passed** (Logging redaction, Storage metadata, Job queue, Worker recovery)
  - M5 (`test_m5_audio_intelligence.py`): **2 passed** (Analysis confidence, Manual override, Waveform, Worker analysis)
  - M6 (`test_m6_music_production.py`): **5 passed** (Seeded MIDI, Arrangement, Library search/favorite/upload, FLAC/Mono mastering & async export, Context-aware AI)
  - M7 (`test_m7_security_and_product.py`): **3 passed** (Security headers & login rate limit, Project ownership & storage bytes, Jobs list & safe temp storage cleanup)

## 2. Frontend Verification
- **Typecheck:** `npm run typecheck` (`tsc --noEmit`) — **Passed (0 errors)**
- **Production Build:** `npm run build` (`next build`) — **Passed (7/7 static pages generated, `/studio/[id]` First Load JS reduced from `22.6 kB` to `14.4 kB`)**
