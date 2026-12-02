"""Vietnamese AI Producer Assistant routes with Structured Actions."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import Project
from app.schemas.schemas import AssistantChatRequest, AssistantExecuteRequest
from app.services.assistant import interpret_vietnamese_prompt, validate_and_execute_actions

router = APIRouter(prefix="/api/assistant", tags=["AI Producer Assistant"])


@router.post("/chat")
def assistant_chat(
    body: AssistantChatRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    interpretation = interpret_vietnamese_prompt(body.prompt, project)
    executed = None
    if body.auto_execute and interpretation["understood"] and not interpretation["requires_confirmation"]:
        executed = validate_and_execute_actions(db, project, interpretation["actions"])

    return {
        "interpretation": interpretation,
        "executed": executed,
    }


@router.post("/execute")
def assistant_execute(
    body: AssistantExecuteRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    try:
        result = validate_and_execute_actions(db, project, body.actions)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "ok": True,
        "result": result,
        "project": {
            "id": project.id,
            "genre": project.genre,
            "target_bpm": project.target_bpm,
            "target_key": project.target_key,
            "editor_state": project.editor_state,
            "mixer_state": project.mixer_state,
        },
    }
