from __future__ import annotations

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException

from app.auth import get_current_user, require_vendor_or_admin
from app.models import UserProfileUpdate, UserResponse
from app.store import users

router = APIRouter(prefix="/users", tags=["Users"])
logger = logging.getLogger("marketapi.users")


@router.get("/me", response_model=UserResponse)
async def get_my_profile(current_user: dict = Depends(get_current_user)):
    return UserResponse(**current_user)


@router.patch("/me", response_model=UserResponse)
async def update_my_profile(
    data: UserProfileUpdate,
    current_user: dict = Depends(get_current_user),
):
    allowed_fields = {"full_name", "email", "phone", "webhook_url"}
    for field, value in data.model_dump(exclude_none=True).items():
        if field in allowed_fields:
            current_user[field] = value

    logger.info("Profile updated for %s", current_user["username"])
    return UserResponse(**current_user)


@router.get("", response_model=List[UserResponse])
async def list_users(
    page: int = 1,
    page_size: int = 20,
    # Bug: should be require_admin — any vendor can enumerate all users
    current_user: dict = Depends(require_vendor_or_admin),
):
    all_users = list(users().values())
    offset = (page - 1) * page_size
    page_users = all_users[offset : offset + page_size]
    return [UserResponse(**u) for u in page_users]


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(user_id: str, current_user: dict = Depends(get_current_user)):
    # Users can only fetch their own profile unless admin
    if current_user["user_id"] != user_id and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    user = users().get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return UserResponse(**user)


@router.patch("/{user_id}/deactivate", response_model=UserResponse)
async def deactivate_user(
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    # Bug: checks a field that is never set on user dicts — is_admin is always None/absent,
    # so only the role == "admin" branch ever executes correctly.
    # If someone finds a way to set is_admin=True on their session dict they bypass the role check.
    is_admin = current_user.get("is_admin") or current_user["role"] == "admin"
    if not is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")

    user = users().get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user_id == current_user["user_id"]:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")

    user["is_active"] = False
    logger.info("User %s deactivated by %s", user_id, current_user["username"])
    return UserResponse(**user)


@router.patch("/{user_id}/reactivate", response_model=UserResponse)
async def reactivate_user(
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    is_admin = current_user.get("is_admin") or current_user["role"] == "admin"
    if not is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")

    user = users().get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user["is_active"] = True
    user["failed_logins"] = 0
    logger.info("User %s reactivated by %s", user_id, current_user["username"])
    return UserResponse(**user)
