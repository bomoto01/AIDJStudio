# M7 UI/UX & Design System Report

## 1. Dark Studio Design System (`StudioPrimitives.tsx` & `globals.css`)
- **Theme**: Dark Studio (`#0b0718` background, SynthWave Pink / Neon Purple & Cyan accents, custom scrollbars).
- **Reusable Primitives** (`frontend/src/components/ui/StudioPrimitives.tsx`):
  - `ToastProvider` / `useToast`: non-blocking feedback (`success`, `error`, `warning`, `info`) with `aria-live="polite"`.
  - `ConfirmDialog`: accessible modal requiring explicit confirmation before deleting projects or cleaning up temp files.
  - `StatusBadge`: consistent status indicators (`ready`, `queued`, `running`, `completed`, `failed`, `retrying`, `cancelled`, `archived`).
  - `EmptyState`: clear call-to-action when lists are empty.
- **Error Boundary**: `frontend/src/app/error.tsx` catches unexpected UI errors without leaking stack traces.

## 2. Dashboard, Workflow, Jobs & Storage UI
- **Projects Dashboard** (`/projects`): Search, Sort (`recent`, `name`, `bpm`), Rename modal, Duplicate, Archive, Delete with `ConfirmDialog`, per-project storage usage, and last modified date.
- **Guided Studio Workflow** (`/studio/[id]`): 8-stage workflow bar (`1. Upload` -> `8. Export`) showing completed checkmarks and active stage.
- **Job Monitoring & Storage** (`/settings`): Job status filter, retry/cancel controls bounded by `max_retries`, job detail modal, real B2 quota breakdown (`UNAVAILABLE` when unverified), file list, and safe temp cleanup.
