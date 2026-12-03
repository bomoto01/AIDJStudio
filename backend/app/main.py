"""AI DJ STUDIO - FastAPI Backend Entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import analysis, assistant, auth, editor, export, generator, jobs, library, mixer, projects, remix, stems, tracks
from app.core.config import get_settings
from app.core.database import Base, check_database_health, engine, is_sqlite
from app.services.quota_guard import quota_guard

settings = get_settings()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), geolocation=()"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_config()
    if is_sqlite:
        Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Cloud-first, Free-first AI Music Production & DJ Remix Studio API",
    lifespan=lifespan,
)

_allowed_origins = [
    u.strip().rstrip("/")
    for u in settings.frontend_url.split(",")
    if u.strip()
] + ["http://localhost:3000", "http://127.0.0.1:3000"]

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_origin_regex=r"^https://[a-zA-Z0-9-]+\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(tracks.router)
app.include_router(analysis.router)
app.include_router(stems.router)
app.include_router(library.router)
app.include_router(generator.router)
app.include_router(remix.router)
app.include_router(editor.router)
app.include_router(mixer.router)
app.include_router(assistant.router)
app.include_router(export.router)
app.include_router(jobs.router)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "app": settings.app_name,
        "env": settings.app_env,
        "storage_provider": settings.storage_provider,
    }


@app.get("/health/database")
def health_database():
    res = check_database_health()
    if res["status"] != "ok":
        raise HTTPException(status_code=503, detail="Database unavailable")
    return res


@app.get("/health/storage")
def health_storage():
    q = quota_guard.get_status(settings)
    if not q["quota_verified"]:
        raise HTTPException(status_code=503, detail="Storage provider unavailable")
    return {
        "status": "ok",
        "provider": q["provider"],
        "actual_bucket_bytes": q["actual_bucket_bytes"],
        "application_quota_bytes": q["application_quota_bytes"],
    }
