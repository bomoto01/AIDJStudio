"""Owner-only JWT authentication and signed URL helpers."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from typing import Annotated

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


def verify_password(plain_password: str, configured_password: str) -> bool:
    """Verify against either a bcrypt hash or a dev plaintext password."""
    if configured_password.startswith("$2b$") or configured_password.startswith("$2a$"):
        return bcrypt.checkpw(plain_password.encode("utf-8"), configured_password.encode("utf-8"))
    return hmac.compare_digest(plain_password, configured_password)


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def create_access_token(subject: str, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {
        "sub": subject,
        "role": "owner",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str, settings: Settings) -> dict:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        if payload.get("role") != "owner" or payload.get("sub") != settings.owner_email:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chỉ chủ sở hữu mới có quyền truy cập.",
            )
        return payload
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token xác thực không hợp lệ.",
        ) from exc


def require_owner(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    """FastAPI dependency enforcing owner-only authentication."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu đăng nhập chủ sở hữu.",
        )
    payload = decode_access_token(credentials.credentials, settings)
    return str(payload["sub"])


def create_signed_media_token(storage_key: str, expires_in: int = 3600) -> tuple[str, int]:
    """Create HMAC signature for local signed media URLs."""
    settings = get_settings()
    exp = int(datetime.now(timezone.utc).timestamp()) + expires_in
    msg = f"{storage_key}:{exp}".encode("utf-8")
    sig = hmac.new(settings.jwt_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return sig, exp


def verify_signed_media_token(storage_key: str, sig: str, exp: int) -> bool:
    settings = get_settings()
    if int(datetime.now(timezone.utc).timestamp()) > exp:
        return False
    msg = f"{storage_key}:{exp}".encode("utf-8")
    expected = hmac.new(settings.jwt_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)
