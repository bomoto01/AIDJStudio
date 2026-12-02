# M8 Backup & Recovery Runbook

## 1. Database (Supabase PostgreSQL)
- **Backup:** Use Supabase Dashboard daily backups or `pg_dump` before any schema change.
- **Migration Rollback:** Inspect `alembic current`; if a future migration fails, restore snapshot or run `alembic downgrade -1` (only after verifying non-destructive column safety).

## 2. Object Storage (Backblaze B2)
- **Protection:** Private bucket; application never deletes source tracks except on explicit confirmed project deletion.
- **Orphan Cleanup:** Use `POST /api/storage/cleanup` (or the "Dọn file tạm" button in `/settings`) to safely purge unreferenced local `tmp/` files.

## 3. Application & Worker Recovery
- **Worker Crash:** Restart `python -m app.workers.main`; `recover_stale_jobs()` automatically re-queues stale jobs without duplicating `ExportFile` records.
- **Re-deploy:** Redeploy containers with `.env` / dashboard environment variables restored from your secret manager.
