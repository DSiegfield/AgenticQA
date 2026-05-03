from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth import get_current_user, require_admin
from app.store import notifications, users

router = APIRouter(prefix="/notifications", tags=["Notifications"])
logger = logging.getLogger("marketapi.notifications")


# ──────────────────────────── Models ────────────────────────────────

class NotificationCreate(BaseModel):
    """Admin-only: send a notification to one or more users."""
    user_ids: List[str]             # empty list = broadcast to ALL users
    type: str
    title: str
    body: str
    metadata: Optional[dict] = {}


class BulkReadRequest(BaseModel):
    notification_ids: List[str]


# ──────────────────────────── Routes ────────────────────────────────

@router.get("", response_model=List[dict])
async def list_my_notifications(
    unread_only: bool = False,
    type_filter: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    user_notifs = [
        n for n in notifications().values()
        if n["user_id"] == current_user["user_id"]
    ]

    if unread_only:
        user_notifs = [n for n in user_notifs if not n["is_read"]]
    if type_filter:
        user_notifs = [n for n in user_notifs if n["type"] == type_filter]

    user_notifs.sort(key=lambda n: n["created_at"], reverse=True)
    offset = (page - 1) * page_size
    return user_notifs[offset : offset + page_size]


@router.get("/unread-count")
async def unread_count(current_user: dict = Depends(get_current_user)):
    count = sum(
        1 for n in notifications().values()
        if n["user_id"] == current_user["user_id"] and not n["is_read"]
    )
    return {"user_id": current_user["user_id"], "unread": count}


@router.patch("/{notification_id}/read")
async def mark_read(notification_id: str, current_user: dict = Depends(get_current_user)):
    notif = notifications().get(notification_id)
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    # Bug: ownership NOT verified — any authenticated user can mark any notification
    # as read, including notifications belonging to other users.
    notif["is_read"] = True
    return {"notification_id": notification_id, "is_read": True}


@router.patch("/bulk-read")
async def bulk_mark_read(
    data: BulkReadRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Mark multiple notifications as read in one request.
    Bug: no ownership check — IDs belonging to other users are silently updated.
    Also: no cap on list size (DoS: 100 000 IDs in one call).
    """
    store = notifications()
    updated = []
    not_found = []

    for nid in data.notification_ids:
        notif = store.get(nid)
        if not notif:
            not_found.append(nid)
            continue
        notif["is_read"] = True
        updated.append(nid)

    return {"updated": len(updated), "not_found": not_found}


@router.patch("/read-all")
async def mark_all_read(current_user: dict = Depends(get_current_user)):
    count = 0
    for notif in notifications().values():
        if notif["user_id"] == current_user["user_id"] and not notif["is_read"]:
            notif["is_read"] = True
            count += 1
    return {"marked_read": count}


@router.delete("/{notification_id}", status_code=204)
async def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    store = notifications()
    notif = store.get(notification_id)
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    if notif["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Cannot delete another user's notification")

    del store[notification_id]


@router.post("/send", status_code=201)
async def send_notification(
    data: NotificationCreate,
    current_user: dict = Depends(require_admin),
):
    """
    Admin endpoint to push notifications.
    - If user_ids is empty, broadcasts to ALL users (unlimited blast with no confirmation).
    - metadata dict is stored as-is with no schema validation — arbitrary keys accepted,
      including deeply nested objects that bloat per-notification memory usage.
    """
    all_users = users()
    target_ids = data.user_ids if data.user_ids else list(all_users.keys())

    created = []
    store = notifications()
    now = datetime.now(timezone.utc).isoformat()

    for uid in target_ids:
        if uid not in all_users:
            continue   # silently skip unknown user_ids instead of returning an error

        nid = f"notif_{uuid.uuid4().hex[:8]}"
        notif = {
            "notification_id": nid,
            "user_id": uid,
            "type": data.type,
            "title": data.title,
            "body": data.body,
            "is_read": False,
            "metadata": data.metadata,
            "created_at": now,
        }
        store[nid] = notif
        created.append(nid)

    logger.info(
        "Admin %s sent '%s' notification to %d user(s)",
        current_user["username"], data.type, len(created),
    )
    return {"sent": len(created), "notification_ids": created}


@router.get("/admin/all")
async def admin_list_all(
    user_id: Optional[str] = None,
    unread_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: dict = Depends(require_admin),
):
    """Admin view of all notifications across all users."""
    all_notifs = list(notifications().values())

    if user_id:
        all_notifs = [n for n in all_notifs if n["user_id"] == user_id]
    if unread_only:
        all_notifs = [n for n in all_notifs if not n["is_read"]]

    all_notifs.sort(key=lambda n: n["created_at"], reverse=True)
    offset = (page - 1) * page_size

    return {
        "total": len(all_notifs),
        "page": page,
        "items": all_notifs[offset : offset + page_size],
    }
