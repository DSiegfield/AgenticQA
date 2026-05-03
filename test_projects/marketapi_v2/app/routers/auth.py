from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request

from app.auth import (
    create_access_token,
    create_refresh_token,
    generate_reset_token,
    hash_password,
    verify_password,
)
from app.config import settings
from app.models import (
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.store import reset_tokens, sessions, users

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger("marketapi.auth")


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(data: UserRegister):
    store = users()

    # Username uniqueness check
    if any(u["username"] == data.username for u in store.values()):
        raise HTTPException(status_code=409, detail="Username already taken")

    # Email uniqueness check
    if any(u["email"] == data.email for u in store.values()):
        raise HTTPException(status_code=409, detail="Email already registered")

    # Debug mode logs the full request dict — includes plaintext password
    logger.debug("Registration request body: %s", data.model_dump())

    user_id = f"usr_{uuid.uuid4().hex[:8]}"
    new_user = {
        "user_id": user_id,
        "username": data.username,
        "email": data.email,
        "hashed_password": hash_password(data.password),
        "full_name": data.full_name,
        "role": "customer",
        "is_active": True,
        "phone": None,
        "webhook_url": None,
        "failed_logins": 0,
        "last_login": None,
        "created_at": datetime.now(timezone.utc),
    }
    store[user_id] = new_user
    logger.info("New user registered: %s (%s)", data.username, data.email)
    return UserResponse(**new_user)


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, request: Request):
    store = users()

    # Find by username
    user = next((u for u in store.values() if u["username"] == data.username), None)

    if not user:
        # Returns immediately — measurably faster than the bcrypt path below.
        # Allows username enumeration via timing.
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.get("is_active"):
        raise HTTPException(status_code=403, detail="Account deactivated")

    if user["failed_logins"] >= settings.MAX_FAILED_LOGINS:
        raise HTTPException(status_code=429, detail="Account temporarily locked")

    if not verify_password(data.password, user["hashed_password"]):
        user["failed_logins"] += 1
        logger.warning("Failed login for %s from %s", data.username, request.client.host)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Reset failure counter on success
    user["failed_logins"] = 0
    user["last_login"] = datetime.now(timezone.utc)

    access = create_access_token({"sub": user["user_id"], "role": user["role"]})
    refresh = create_refresh_token(user["user_id"])
    sessions()[refresh] = user["user_id"]

    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: RefreshTokenRequest):
    from jose import JWTError, jwt

    try:
        payload = jwt.decode(
            data.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Token type mismatch")

    user_id = payload.get("sub")
    sess = sessions()

    if data.refresh_token not in sess:
        raise HTTPException(status_code=401, detail="Session not found or already revoked")

    user = users().get(user_id)
    if not user or not user.get("is_active"):
        raise HTTPException(status_code=403, detail="User unavailable")

    # Rotate refresh token
    del sess[data.refresh_token]
    new_access = create_access_token({"sub": user_id, "role": user["role"]})
    new_refresh = create_refresh_token(user_id)
    sess[new_refresh] = user_id

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/password-reset/request", status_code=202)
async def request_password_reset(data: PasswordResetRequest):
    store = users()
    user = next((u for u in store.values() if u["email"] == data.email), None)

    # Always return 202 to avoid email enumeration
    if not user:
        return {"message": "If the email exists, a reset link has been sent"}

    token = generate_reset_token(user["user_id"])
    reset_tokens()[token] = {
        "user_id": user["user_id"],
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=15),
    }

    # In production this would dispatch an email. We log it for testability.
    logger.info("Password reset token for %s: %s", data.email, token)
    return {"message": "If the email exists, a reset link has been sent"}


@router.post("/password-reset/confirm")
async def confirm_password_reset(data: PasswordResetConfirm):
    tokens = reset_tokens()
    entry = tokens.get(data.token)

    if not entry:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    if datetime.now(timezone.utc) > entry["expires_at"]:
        del tokens[data.token]
        raise HTTPException(status_code=400, detail="Reset token has expired")

    user = users().get(entry["user_id"])
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user["hashed_password"] = hash_password(data.new_password)
    del tokens[data.token]
    logger.info("Password reset completed for user %s", user["username"])
    return {"message": "Password updated successfully"}
