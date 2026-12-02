# M8 Frontend Production Deployment Guide

## 1. Build & Runtime
- **Verification:** `npm run typecheck` (`tsc --noEmit`) and `npm run build` (`next build`) pass with 0 errors.
- **Environment Variable:** Set `NEXT_PUBLIC_API_URL` (e.g. `https://your-backend-domain.onrender.com`) in your hosting dashboard (`frontend/.env.example`). No secrets are stored in frontend.
- **Container:** `frontend/Dockerfile` builds production Next.js bundle and starts `npm run start` on port `3000`.
- **Browser Audio:** Web Audio / Tone.js playback requires an initial user click/gesture (handled by Play/Deck buttons).
