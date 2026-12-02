# M8 Supabase PostgreSQL Production Readiness

## 1. Verified State
- **Alembic Current:** `0004_m5_analysis_stems (head)`
- **Alembic Heads:** `0004_m5_analysis_stems (head)` (single linear head, zero divergence)
- **Schema Types:** `BigInteger` for file sizes (`file_size_bytes`), `JSONB` for `editor_state`, `mixer_state`, `midi_data`, `waveform_peaks`, `structured_actions`, `payload`, `result`.
- **Job Queue:** PostgreSQL `FOR UPDATE SKIP LOCKED` in `backend/app/workers/queue.py`.
- **Ownership:** `Project.owner_id` enforced in `backend/app/api/projects.py`.

## 2. Production Rules
1. Never run destructive migrations or `Base.metadata.drop_all` against Supabase production.
2. Apply future migrations safely via `alembic upgrade head`.
3. Use Supabase Session/Transaction Pooler (`SUPABASE_DATABASE_URL` with `?sslmode=require`).
4. Enable scheduled backups or export `pg_dump` snapshots before any schema change.
