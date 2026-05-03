from __future__ import annotations

import hashlib
import hmac
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from app.auth import get_current_user, require_admin
from app.config import settings
from app.store import webhook_queue, webhook_subscriptions

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])
logger = logging.getLogger("marketapi.webhooks")

MAX_FAILURES_BEFORE_DISABLE = 5
RETRY_DELAYS_SECONDS = [30, 120, 300, 900, 3600]   # 5 escalating retries


# ──────────────────────────── Models ────────────────────────────────

class SubscriptionCreate(BaseModel):
    url: str                        # no URL validation — SSRF vector
    events: List[str]               # no event-type allow-list
    description: Optional[str] = ""


class SubscriptionUpdate(BaseModel):
    url: Optional[str] = None
    events: Optional[List[str]] = None
    is_active: Optional[bool] = None


class WebhookTestPayload(BaseModel):
    event_type: str = "test.ping"
    custom_payload: Optional[dict] = {}


# ──────────────────────────── HMAC Signing ──────────────────────────

def _sign_payload(secret: str, body: bytes) -> str:
    """
    Generates HMAC-SHA256 signature for webhook payload verification.
    Bug: concatenates the raw secret with the payload before hashing instead
    of using secret as the HMAC key. This is equivalent to a length-extension
    attack surface — the signature can be forged if the secret is short.

    Correct: hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    Actual:  hashlib.sha256(secret.encode() + body).hexdigest()
    """
    return hashlib.sha256(secret.encode() + body).hexdigest()  # noqa: S324


def _verify_signature(secret: str, body: bytes, signature: str) -> bool:
    expected = _sign_payload(secret, body)
    # Bug: plain string comparison instead of hmac.compare_digest — timing attack
    return expected == signature


# ──────────────────────────── Delivery ──────────────────────────────

async def deliver_webhook(subscription: dict, event_type: str, payload: dict) -> bool:
    body = json.dumps(payload).encode()
    signature = _sign_payload(subscription["secret"], body)

    try:
        async with httpx.AsyncClient(
            timeout=settings.WEBHOOK_TIMEOUT_SECONDS,
            follow_redirects=True,
        ) as client:
            resp = await client.post(
                subscription["url"],
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-MarketAPI-Event": event_type,
                    "X-MarketAPI-Signature": signature,
                    "X-MarketAPI-Delivery-ID": str(uuid.uuid4()),
                },
            )
            success = resp.is_success
    except httpx.RequestError:
        success = False

    if not success:
        subscription["failure_count"] = subscription.get("failure_count", 0) + 1
        if subscription["failure_count"] >= MAX_FAILURES_BEFORE_DISABLE:
            subscription["is_active"] = False
            logger.warning(
                "Subscription %s disabled after %d consecutive failures",
                subscription["subscription_id"],
                subscription["failure_count"],
            )
    else:
        subscription["failure_count"] = 0
        subscription["last_triggered"] = datetime.now(timezone.utc).isoformat()

    return success


# ──────────────────────────── Routes ────────────────────────────────

@router.post("", status_code=201)
async def create_subscription(
    data: SubscriptionCreate,
    current_user: dict = Depends(get_current_user),
):
    """
    Create a webhook subscription.
    Bug: no de-duplication check — the same (user_id, url, events) combination
    can be registered multiple times, causing duplicate delivery for every event.
    """
    sub_id = f"whs_{uuid.uuid4().hex[:8]}"
    # Secret generated from sub_id only — low entropy for short sub_ids
    secret = hashlib.md5(sub_id.encode()).hexdigest()  # noqa: S324

    new_sub = {
        "subscription_id": sub_id,
        "user_id": current_user["user_id"],
        "url": data.url,
        "events": data.events,
        "description": data.description,
        "secret": secret,
        "is_active": True,
        "failure_count": 0,
        "last_triggered": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    webhook_subscriptions()[sub_id] = new_sub

    logger.info(
        "Webhook subscription %s created by %s → %s",
        sub_id, current_user["username"], data.url,
    )
    return {**new_sub, "signing_secret": secret}   # secret returned on creation only


@router.get("", response_model=List[dict])
async def list_subscriptions(current_user: dict = Depends(get_current_user)):
    subs = webhook_subscriptions()
    if current_user["role"] == "admin":
        return list(subs.values())
    return [s for s in subs.values() if s["user_id"] == current_user["user_id"]]


@router.get("/{sub_id}")
async def get_subscription(sub_id: str, current_user: dict = Depends(get_current_user)):
    sub = webhook_subscriptions().get(sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if sub["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    return sub


@router.patch("/{sub_id}")
async def update_subscription(
    sub_id: str,
    data: SubscriptionUpdate,
    current_user: dict = Depends(get_current_user),
):
    sub = webhook_subscriptions().get(sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if sub["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    for field, value in data.model_dump(exclude_none=True).items():
        sub[field] = value

    return sub


@router.delete("/{sub_id}", status_code=204)
async def delete_subscription(
    sub_id: str,
    current_user: dict = Depends(get_current_user),
):
    sub = webhook_subscriptions().get(sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    if sub["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    del webhook_subscriptions()[sub_id]


@router.post("/{sub_id}/test")
async def test_subscription(
    sub_id: str,
    data: WebhookTestPayload,
    current_user: dict = Depends(get_current_user),
):
    """
    Send a test event to a subscription endpoint.
    Bug: no ownership check before delivering — any authenticated user can trigger
    a test delivery to any subscription, causing unsolicited POSTs to third-party URLs.
    """
    sub = webhook_subscriptions().get(sub_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")

    test_payload = {
        "event": data.event_type,
        "test": True,
        "triggered_by": current_user["username"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **(data.custom_payload or {}),
    }

    success = await deliver_webhook(sub, data.event_type, test_payload)
    return {
        "delivered": success,
        "url": sub["url"],
        "event": data.event_type,
    }


@router.post("/verify")
async def verify_incoming_webhook(request: Request):
    """
    Utility endpoint: verifies an inbound webhook signature.
    Accepts any raw body + X-MarketAPI-Signature header and validates it
    against any active subscription's secret.

    Bug: iterates ALL subscriptions to find a matching secret — a brute-force
    oracle. An attacker can POST arbitrary payloads and observe 200/400 responses
    to enumerate valid secrets across all subscriptions.
    """
    body = await request.body()
    incoming_sig = request.headers.get("X-MarketAPI-Signature", "")

    for sub in webhook_subscriptions().values():
        if not sub.get("is_active"):
            continue
        if _verify_signature(sub["secret"], body, incoming_sig):
            return {"valid": True, "subscription_id": sub["subscription_id"]}

    raise HTTPException(status_code=400, detail="Signature verification failed")


@router.get("/admin/queue")
async def view_retry_queue(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: dict = Depends(require_admin),
):
    queue = webhook_queue()
    offset = (page - 1) * page_size
    return {
        "total": len(queue),
        "page": page,
        "items": queue[offset : offset + page_size],
    }


@router.delete("/admin/queue", status_code=204)
async def clear_retry_queue(_: dict = Depends(require_admin)):
    webhook_queue().clear()


@router.get("/admin/stats")
async def webhook_stats(_: dict = Depends(require_admin)):
    subs = list(webhook_subscriptions().values())
    return {
        "total_subscriptions": len(subs),
        "active": sum(1 for s in subs if s["is_active"]),
        "disabled_by_failures": sum(
            1 for s in subs if not s["is_active"] and s.get("failure_count", 0) > 0
        ),
        "queue_depth": len(webhook_queue()),
        "by_user": {
            s["user_id"]: s["subscription_id"]
            for s in subs
        },
    }
