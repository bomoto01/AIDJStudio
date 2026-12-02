"""Owner-only authentication routes."""

from collections import defaultdict
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.security import create_access_token, require_owner, verify_password
from app.models.entities import Profile
from app.schemas.schemas import LoginRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["Auth"])

_FAILED_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_WINDOW_SEC = 60.0
_RATE_LIMIT_MAX_ATTEMPTS = 10


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    body: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    recent = [ts for ts in _FAILED_LOGIN_ATTEMPTS[client_ip] if now - ts < _RATE_LIMIT_WINDOW_SEC]
    _FAILED_LOGIN_ATTEMPTS[client_ip] = recent
    if len(recent) >= _RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Quá nhiều lần đăng nhập thất bại. Vui lòng thử lại sau 1 phút.",
        )

    if body.email.strip().lower() != settings.owner_email.lower() or not verify_password(
        body.password, settings.owner_password
    ):
        _FAILED_LOGIN_ATTEMPTS[client_ip].append(now)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu chủ sở hữu không chính xác.",
        )

    _FAILED_LOGIN_ATTEMPTS.pop(client_ip, None)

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
