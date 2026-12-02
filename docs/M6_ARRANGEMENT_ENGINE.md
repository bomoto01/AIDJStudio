# M6 — Arrangement Engine & Multi-Track Production

## 1. Arrangement Templates & Non-Destructive Editing
- `GET /api/remix/arrangement-templates`: curated section layouts for `vinahouse`, `viet_remix`, `edm`, and `house` (`Intro`, `Build-up`, `Drop`, `Breakdown`, `Main`, `Outro`).
- `PUT /api/remix/{remix_id}/arrangement`: updates `ArrangementSection` rows and `RemixVersion.arrangement_json`. Setting `create_new_version: true` branches a new `RemixVersion` without overwriting the original remix.

## 2. Multi-Track Editor Upgrades (`MultiTrackEditor.tsx`)
- **Snap-to-Grid**: toggleable `1/16` (`0.25s`), `1/8` (`0.5s`), `1/4` (`1.0s`) grid snapping on playhead & edits.
- **Undo / Redo**: full history stack in `useStudioStore`.
- **Autosave**: 2.5s debounced autosave to `Project.editor_state` with live status indicator.
- **Format Support**: timeline render supports `WAV`, `MP3 320k`, and `FLAC`.
