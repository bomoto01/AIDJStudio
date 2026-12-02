"""Vietnamese AI Producer Assistant routes with Structured Actions & PostgreSQL Persistence."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_owner
from app.models.entities import AssistantConversation, AssistantMessage, Project
from app.schemas.schemas import AssistantChatRequest, AssistantExecuteRequest
from app.services.assistant import interpret_vietnamese_prompt, validate_and_execute_actions

router = APIRouter(prefix="/api/assistant", tags=["AI Producer Assistant"])


def _get_or_create_conversation(db: Session, project: Project) -> AssistantConversation:
    conv = (
        db.query(AssistantConversation)
        .filter(AssistantConversation.project_id == project.id, AssistantConversation.status == "active")
        .order_by(AssistantConversation.updated_at.desc())
        .first()
    )
    if not conv:
        conv = AssistantConversation(
            user_id=project.owner_id,
            project_id=project.id,
            title=f"AI Producer - {project.name}",
            status="active",
        )
        db.add(conv)
        db.flush()
    return conv


@router.get("/history/{project_id}")
def get_assistant_history(
    project_id: str,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    conv = (
        db.query(AssistantConversation)
        .filter(AssistantConversation.project_id == project_id, AssistantConversation.status == "active")
        .order_by(AssistantConversation.updated_at.desc())
        .first()
    )
    if not conv:
        return {"conversation_id": None, "total": 0, "items": []}

    q = db.query(AssistantMessage).filter(AssistantMessage.conversation_id == conv.id)
    total = q.count()
    msgs = q.order_by(AssistantMessage.created_at.asc()).offset(offset).limit(limit).all()
    return {
        "conversation_id": conv.id,
        "total": total,
        "items": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "model_name": m.model_name,
                "structured_actions": m.structured_actions or [],
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in msgs
        ],
    }


@router.post("/chat")
def assistant_chat(
    body: AssistantChatRequest,
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    project = db.query(Project).filter(Project.id == body.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án.")

    interpretation = interpret_vietnamese_prompt(body.prompt, project, db=db)
    executed = None
    if body.auto_execute and interpretation["understood"] and not interpretation["requires_confirmation"]:
        executed = validate_and_execute_actions(db, project, interpretation["actions"])

    conversation_id = None
    try:
        conv = _get_or_create_conversation(db, project)
        db.add(
            AssistantMessage(
                conversation_id=conv.id,
                role="user",
                content=body.prompt,
                model_name="user",
                structured_actions=[],
            )
        )
        db.add(
            AssistantMessage(
                conversation_id=conv.id,
                role="assistant",
                content=interpretation["reply"],
                model_name=str(interpretation.get("llm_provider", "deterministic")),
                structured_actions=interpretation.get("actions") or [],
            )
        )
        db.commit()
        conversation_id = conv.id
    except Exception:
        db.rollback()

    return {
        "conversation_id": conversation_id,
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
