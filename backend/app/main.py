"""AI DJ STUDIO - FastAPI Backend Entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import analysis, assistant, auth, editor, export, generator, jobs, library, mixer, projects, remix, stems, tracks
from app.core.config import get_settings
from app.core.database import Base, engine

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Cloud-first, Free-first AI Music Production & DJ Remix Studio API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:3000", "http://127.0.0.1:3000"],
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
