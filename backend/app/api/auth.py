"""Owner-only authentication routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import create_access_token, require_owner, verify_password
from app.models.entities import Profile
from app.schemas.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
def login(
    body: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    if body.email.strip().lower() != settings.owner_email.lower() or not verify_password(
        body.password, settings.owner_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu chủ sở hữu không chính xác.",
        )

    profile = db.query(Profile).filter(Profile.email == settings.owner_email).first()
    if not profile:
        profile = Profile(email=settings.owner_email, display_name="Chủ sở hữu AI DJ STUDIO", role="owner")
        db.add(profile)
        db.commit()

    token = create_access_token(settings.owner_email, settings)
    return TokenResponse(
        access_token=token,
        owner_email=settings.owner_email,
        expires_in_minutes=settings.jwt_expire_minutes,
    )


@router.get("/me")
def me(
    owner_email: Annotated[str, Depends(require_owner)],
    db: Annotated[Session, Depends(get_db)],
):
    profile = db.query(Profile).filter(Profile.email == owner_email).first()
    return {
        "id": profile.id if profile else "owner",
        "email": owner_email,
        "display_name": profile.display_name if profile else "Chủ sở hữu AI DJ STUDIO",
        "role": "owner",
    }
