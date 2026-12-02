# M8 Production Deployment Architecture

## 1. Split Deployment Topology (Free-First & Personal Project Friendly)

| Component | Recommended Host | Tier / Conditions & Limitations |
|---|---|---|
| **Frontend (Next.js)** | **Vercel** (Hobby) or **Cloudflare Pages** | Free tier for personal non-commercial use; no card required on Hobby; automatic HTTPS & global CDN. Set `NEXT_PUBLIC_API_URL` in dashboard. |
| **Backend API (FastAPI)** | **Render** (Free Web Service) or **Hugging Face Spaces** (Docker) | Render Free Web Service spins down after 15 min idle (cold start ~30–50s) and has monthly free hours. HF Spaces CPU Basic (2 vCPU, 16 GB RAM) stays running while active, sleeps after inactivity. |
| **Standalone Worker** | **Render Background Worker** (Paid) OR **Local/VPS/Docker** (`python -m app.workers.main`) | Note: Render Background Workers are not included in Render's no-card free tier. For zero-cost operation, run `python -m app.workers.main` on a free-tier Linux VPS (e.g. Oracle Always Free) or on-demand via Docker when batch-processing heavy jobs. |
| **Database** | **Supabase PostgreSQL** (Free Plan) | Already live & verified (`0004_m5_analysis_stems`). Free tier pauses after 7 days of zero DB activity; 500 MB DB limit. |
| **Object Storage** | **Backblaze B2** (10 GB Free Storage) | Already live & verified (`aidjstudio-media-2026`). Private bucket; free 10 GB storage, daily egress caps apply. |
| **AI Services** | **Google Gemini API** (Free Tier) | Backend-only `GEMINI_API_KEY`; subject to free-tier rate limits, with automatic deterministic Vietnamese fallback. |

> **Honest Disclaimer:** No third-party cloud tier is guaranteed "free forever" without limits. Services may sleep on inactivity or stop when monthly quotas are exhausted.
