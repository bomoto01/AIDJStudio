# Tài Liệu API — AI DJ STUDIO

Base URL mặc định: `http://localhost:8000` (Swagger UI tại `/docs`).

- **Auth**: `POST /api/auth/login`, `GET /api/auth/me`
- **Projects**: `GET /api/projects`, `POST /api/projects`, `GET /api/projects/{id}`, `PATCH /api/projects/{id}`, `POST /api/projects/{id}/duplicate`, `DELETE /api/projects/{id}`, `GET/POST /api/projects/{id}/versions`, `POST /api/projects/{id}/rollback/{version_id}`, `GET /api/projects/{id}/backup`
- **Tracks & Media**: `GET /api/tracks/project/{project_id}`, `POST /api/tracks/upload`, `DELETE /api/tracks/{id}`, `GET /api/media/stream`
- **Analysis**: `POST /api/analysis/analyze/{track_id}`, `GET /api/analysis/{track_id}`, `PUT /api/analysis/{analysis_id}/segments`
- **Stems**: `GET /api/stems/status`, `GET /api/stems/track/{track_id}`, `POST /api/stems/separate/{track_id}`
- **Library**: `GET /api/library`
- **Generator**: `GET /api/generator/project/{project_id}`, `POST /api/generator/generate`
- **Remix**: `GET /api/remix/project/{project_id}`, `POST /api/remix/create`
- **Mastering**: `POST /api/mastering/evaluate`
- **Assistant**: `POST /api/assistant/chat`, `POST /api/assistant/execute`
- **Export**: `GET /api/export/project/{project_id}`, `POST /api/export`
- **System & Jobs**: `GET /api/system/overview`, `POST /api/system/jobs/{id}/cancel`, `POST /api/system/jobs/{id}/retry`, `GET/PUT /api/system/settings`, `GET /health`
