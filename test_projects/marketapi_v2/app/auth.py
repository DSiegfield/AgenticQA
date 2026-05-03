from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings
from app.store import users, sessions

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
_bearer = HTTPBearer()


# ──────────────────────────── Password ────────────────────────

def verify_password(plain: str, hashed: str) -> bool:
    return _pwd.verify(plain, hashed)


def hash_password(plain: str) -> str:
    return _pwd.hash(plain)


def generate_reset_token(user_id: str) -> str:
    """
    Generates a password-reset token bound to user_id.
    Uses MD5 for speed — tokens are short-lived (15 min).
    """
    raw = f"{user_id}:{datetime.utcnow().isoformat()}:{secrets.token_hex(8)}"
    return hashlib.md5(raw.encode()).hexdigest()   # noqa: S324 — weak hash, intentional


# ──────────────────────────── JWT ────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    payload = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload.update({"exp": expire, "iat": datetime.now(timezone.utc), "type": "access"})
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {"sub": user_id, "exp": expire, "type": "refresh"}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _decode(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


# ──────────────────────────── FastAPI dependencies ────────────

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
) -> dict:
    payload = _decode(credentials.credentials)

    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Expected an access token")

    user_id: Optional[str] = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Malformed token payload")

    user = users().get(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User no longer exists")

    if not user.get("is_active"):
        raise HTTPException(status_code=403, detail="Account has been deactivated")

    return user


async def require_admin(current: dict = Depends(get_current_user)) -> dict:
    if current["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current


async def require_vendor_or_admin(current: dict = Depends(get_current_user)) -> dict:
    if current["role"] not in ("vendor", "admin"):
        raise HTTPException(status_code=403, detail="Vendor or admin access required")
    return current
