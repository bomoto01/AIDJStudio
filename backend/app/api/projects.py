"""Project management, autosave, version history, rollback, and backup routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import ExportFile, Profile, Project, ProjectVersion, SourceTrack, UsageLog
from app.schemas.schemas import ProjectCreate, ProjectSnapshotRequest, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def _get_or_create_owner_profile(db: Session, email: str) -> Profile:
    profile = db.query(Profile).filter(Profile.email == email).first()
    if not profile:
        profile = Profile(email=email, display_name="Chủ sở hữu Studio", role="owner")
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _get_owned_project(db: Session, project_id: str, owner_email: str) -> Project:
    owner = _get_or_create_owner_profile(db, owner_email)
    project = db.query(Project).filter(Project.id == project_id, Project.owner_id == owner.id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    return project


def _serialize_project(p: Project, storage_bytes: int = 0) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description,
        "genre": p.genre,
        "target_bpm": p.target_bpm,
        "target_key": p.target_key,
        "status": p.status,
        "is_archived": p.is_archived,
        "storage_bytes": storage_bytes,
        "editor_state": p.editor_state or {},
        "mixer_state": p.mixer_state or {},
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


@router.get("")
def list_projects(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    include_archived: bool = False,
):
    owner = _get_or_create_owner_profile(db, owner_email)
    q = db.query(Project).filter(Project.owner_id == owner.id)
    if not include_archived:
        q = q.filter(Project.is_archived.is_(False))
    items = q.order_by(Project.updated_at.desc()).all()

    track_sizes = dict(
        db.query(SourceTrack.project_id, func.coalesce(func.sum(SourceTrack.file_size_bytes), 0))
        .group_by(SourceTrack.project_id)
        .all()
    )
    export_sizes = dict(
        db.query(ExportFile.project_id, func.coalesce(func.sum(ExportFile.file_size_bytes), 0))
        .group_by(ExportFile.project_id)
        .all()
    )
    return {
        "items": [
            _serialize_project(p, storage_bytes=int(track_sizes.get(p.id, 0)) + int(export_sizes.get(p.id, 0)))
            for p in items
        ]
    }


@router.post("", status_code=201)
def create_project(
    body: ProjectCreate,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    owner = _get_or_create_owner_profile(db, owner_email)
    project = Project(
        owner_id=owner.id,
        name=body.name,
        description=body.description,
        genre=body.genre,
        target_bpm=body.target_bpm,
        target_key=body.target_key,
        editor_state={"zoom": 1.0, "tracks": [], "vocal_mode": "keep_vocal", "melody_mode": "ai_lead"},
        mixer_state={"crossfader": 0.5, "master_volume": 0.9, "deck_a": {}, "deck_b": {}},
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    db.add(
        ProjectVersion(
            project_id=project.id,
            version_number=1,
            label="Khởi tạo dự án",
            snapshot={
                "target_bpm": project.target_bpm,
                "genre": project.genre,
                "target_key": project.target_key,
                "editor_state": project.editor_state,
                "mixer_state": project.mixer_state,
            },
        )
    )
    db.add(UsageLog(action="project.create", resource_type="project", meta={"project_id": project.id}))
    db.commit()
    return _serialize_project(project)


@router.get("/{project_id}")
def get_project(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = _get_owned_project(db, project_id, owner_email)
    return _serialize_project(project)


@router.patch("/{project_id}")
def update_project(
    project_id: str,
    body: ProjectUpdate,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = _get_owned_project(db, project_id, owner_email)
    for field in ("name", "description", "genre", "target_bpm", "target_key", "is_archived", "editor_state", "mixer_state"):
        val = getattr(body, field)
        if val is not None:
            setattr(project, field, val)
    db.commit()
    db.refresh(project)
    return _serialize_project(project)


@router.post("/{project_id}/duplicate", status_code=201)
def duplicate_project(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    src = _get_owned_project(db, project_id, owner_email)
    dup = Project(
        owner_id=src.owner_id,
        name=f"{src.name} (Bản sao)",
        description=src.description,
        genre=src.genre,
        target_bpm=src.target_bpm,
        target_key=src.target_key,
        editor_state=src.editor_state,
        mixer_state=src.mixer_state,
    )
    db.add(dup)
    db.commit()
    db.refresh(dup)
    return _serialize_project(dup)


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = _get_owned_project(db, project_id, owner_email)
    db.delete(project)
    db.commit()
    return {"deleted": True, "id": project_id}


@router.get("/{project_id}/versions")
def list_versions(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    versions = (
        db.query(ProjectVersion)
        .filter(ProjectVersion.project_id == project_id)
        .order_by(ProjectVersion.version_number.desc())
        .all()
    )
    return {
        "items": [
            {
                "id": v.id,
                "version_number": v.version_number,
                "label": v.label,
                "snapshot": v.snapshot,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in versions
        ]
    }


@router.post("/{project_id}/versions", status_code=201)
def create_snapshot(
    project_id: str,
    body: ProjectSnapshotRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    last_ver = (
        db.query(ProjectVersion)
        .filter(ProjectVersion.project_id == project_id)
        .order_by(ProjectVersion.version_number.desc())
        .first()
    )
    next_num = (last_ver.version_number + 1) if last_ver else 1
    ver = ProjectVersion(
        project_id=project_id,
        version_number=next_num,
        label=body.label,
        snapshot={
            "target_bpm": project.target_bpm,
            "genre": project.genre,
            "target_key": project.target_key,
            "editor_state": project.editor_state,
            "mixer_state": project.mixer_state,
        },
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)
    return {"id": ver.id, "version_number": ver.version_number, "label": ver.label}


@router.post("/{project_id}/rollback/{version_id}")
def rollback_version(
    project_id: str,
    version_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == project_id).first()
    ver = db.query(ProjectVersion).filter(ProjectVersion.id == version_id, ProjectVersion.project_id == project_id).first()
    if not project or not ver:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiên bản để khôi phục.")
    snap = ver.snapshot or {}
    project.target_bpm = float(snap.get("target_bpm", project.target_bpm))
    project.genre = str(snap.get("genre", project.genre))
    project.target_key = str(snap.get("target_key", project.target_key))
    project.editor_state = snap.get("editor_state", project.editor_state)
    project.mixer_state = snap.get("mixer_state", project.mixer_state)
    db.commit()
    db.refresh(project)
    return {"rolled_back_to": ver.version_number, "project": _serialize_project(project)}


@router.get("/{project_id}/backup")
def export_project_backup(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")
    return {
        "backup_version": "1.0",
        "project": _serialize_project(project),
        "tracks": [
            {
                "id": t.id,
                "title": t.title,
                "format": t.format,
                "duration_seconds": t.duration_seconds,
                "sample_rate": t.sample_rate,
            }
            for t in project.source_tracks
        ],
        "remix_versions": [
            {
                "id": r.id,
                "name": r.name,
                "genre": r.genre,
                "bpm": r.bpm,
                "musical_key": r.musical_key,
            }
            for r in project.remix_versions
        ],
    }
