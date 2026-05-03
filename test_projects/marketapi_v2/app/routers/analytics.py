from __future__ import annotations

"""
Analytics router — event ingestion and aggregation for the storefront.

Event types: product_view, add_to_cart, remove_from_cart, checkout_start,
             checkout_complete, search, page_view, product_share
"""

import hashlib
import logging
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from app.auth import get_current_user, require_admin, require_vendor_or_admin
from app.store import events, products

router = APIRouter(prefix="/analytics", tags=["Analytics"])
logger = logging.getLogger("marketapi.analytics")

VALID_EVENT_TYPES = {
    "product_view", "add_to_cart", "remove_from_cart",
    "checkout_start", "checkout_complete", "search",
    "page_view", "product_share", "wishlist_add",
}


# ──────────────────────────── Models ────────────────────────────────

class EventIngest(BaseModel):
    type: str
    session_id: str
    payload: Dict[str, Any] = {}    # arbitrary depth — no schema validation
    referrer: Optional[str] = None


class BatchEventIngest(BaseModel):
    events: List[EventIngest]       # no max size — 50 000 events in one POST accepted


# ──────────────────────────── Helpers ───────────────────────────────

def _parse_ts(ts_str: str) -> datetime:
    """Parses ISO timestamp. Returns epoch start on failure instead of raising."""
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return datetime(1970, 1, 1, tzinfo=timezone.utc)


def _session_fingerprint(request: Request) -> str:
    """
    Generates a session fingerprint from IP + User-Agent.
    Bug: uses MD5 of IP+UA without a server-side salt, so the fingerprint is
    reproducible by any attacker who knows the victim's IP and browser string —
    allows session hijacking at the analytics layer (pollutes funnel data).
    """
    ip = request.headers.get("X-Forwarded-For", request.client.host if request.client else "")
    ua = request.headers.get("User-Agent", "")
    raw = f"{ip}:{ua}".encode()
    return hashlib.md5(raw).hexdigest()  # noqa: S324


# ──────────────────────────── Ingestion ─────────────────────────────

@router.post("/events", status_code=202)
async def ingest_event(
    data: EventIngest,
    request: Request,
    current_user: Optional[dict] = Depends(get_current_user),
):
    """
    Single-event ingestion. Auth optional — anonymous events allowed.
    Bug: event type is NOT validated against VALID_EVENT_TYPES when the caller is
    authenticated. Only anonymous callers get an implicit pass-through.
    Authenticated users can inject arbitrary event types into the analytics pipeline,
    poisoning dashboards and funnel reports.
    """
    if current_user is None and data.type not in VALID_EVENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unknown event type: {data.type!r}")
    # Authenticated users: no type check ↑

    evt = {
        "event_id": f"evt_{uuid.uuid4().hex[:8]}",
        "user_id": current_user["user_id"] if current_user else None,
        "session_id": data.session_id,
        "type": data.type,
        "payload": data.payload,
        "referrer": data.referrer,
        "ip": request.headers.get("X-Forwarded-For", ""),
        "user_agent": request.headers.get("User-Agent", ""),
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    events().append(evt)
    return {"accepted": True, "event_id": evt["event_id"]}


@router.post("/events/batch", status_code=202)
async def ingest_batch(
    data: BatchEventIngest,
    request: Request,
    current_user: Optional[dict] = Depends(get_current_user),
):
    """
    Batch ingestion. No upper bound on list size.
    Bug: all events in the batch share the same server-side timestamp.
    Ordering within a batch cannot be reconstructed — funnel analysis breaks
    when two events in the same batch need to be sequenced (e.g. view → add_to_cart).
    """
    if not data.events:
        raise HTTPException(status_code=422, detail="Batch cannot be empty")

    uid = current_user["user_id"] if current_user else None
    now = datetime.now(timezone.utc).isoformat()   # single timestamp for entire batch
    store = events()
    ids = []

    for item in data.events:
        evt = {
            "event_id": f"evt_{uuid.uuid4().hex[:8]}",
            "user_id": uid,
            "session_id": item.session_id,
            "type": item.type,
            "payload": item.payload,
            "referrer": item.referrer,
            "ip": request.headers.get("X-Forwarded-For", ""),
            "user_agent": request.headers.get("User-Agent", ""),
            "ts": now,  # same for all — ordering lost
        }
        store.append(evt)
        ids.append(evt["event_id"])

    return {"accepted": len(ids), "event_ids": ids}


# ──────────────────────────── Aggregations ──────────────────────────

@router.get("/summary")
async def analytics_summary(
    days: int = Query(30, ge=1, le=365),
    _: dict = Depends(require_vendor_or_admin),
):
    """Total event counts broken down by type over the last N days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    recent = [e for e in events() if _parse_ts(e["ts"]) >= cutoff]

    by_type: Counter = Counter(e["type"] for e in recent)
    by_day: defaultdict = defaultdict(int)
    for e in recent:
        day = e["ts"][:10]
        by_day[day] += 1

    return {
        "period_days": days,
        "total_events": len(recent),
        "by_type": dict(by_type),
        "daily_volume": dict(sorted(by_day.items())),
    }


@router.get("/products/views")
async def product_view_counts(
    days: int = Query(30, ge=1, le=365),
    limit: int = Query(10, ge=1, le=100),
    _: dict = Depends(require_vendor_or_admin),
):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    views: Counter = Counter()

    for e in events():
        if e["type"] == "product_view" and _parse_ts(e["ts"]) >= cutoff:
            pid = e.get("payload", {}).get("product_id")
            if pid:
                views[pid] += 1

    prods = products()
    return [
        {
            "product_id": pid,
            "name": prods[pid]["name"] if pid in prods else "Unknown",
            "views": count,
        }
        for pid, count in views.most_common(limit)
    ]


@router.get("/funnel/checkout")
async def checkout_funnel(
    days: int = Query(7, ge=1, le=90),
    _: dict = Depends(require_vendor_or_admin),
):
    """
    Calculates view → cart → checkout → purchase conversion funnel.
    Bug: each stage is counted independently across ALL sessions in the window.
    A session that did view + cart is counted in both stages, but a different
    session that only did checkout_complete is also counted in that stage —
    the funnel stages are NOT sequential per-session, so conversion rates
    can exceed 100% when later-stage counts are higher than earlier ones.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stage_counts = {
        "product_view": 0,
        "add_to_cart": 0,
        "checkout_start": 0,
        "checkout_complete": 0,
    }

    for e in events():
        if e["type"] in stage_counts and _parse_ts(e["ts"]) >= cutoff:
            stage_counts[e["type"]] += 1

    # Conversion rates — divides by product_view, which can be 0 (ZeroDivisionError not guarded)
    base = stage_counts["product_view"] or 1
    return {
        "period_days": days,
        "stages": stage_counts,
        "conversion_rates": {
            "view_to_cart": round(stage_counts["add_to_cart"] / base * 100, 2),
            "view_to_checkout": round(stage_counts["checkout_start"] / base * 100, 2),
            "view_to_purchase": round(stage_counts["checkout_complete"] / base * 100, 2),
        },
    }


@router.get("/sessions")
async def session_analysis(
    days: int = Query(7, ge=1, le=30),
    _: dict = Depends(require_vendor_or_admin),
):
    """Session-level aggregation: depth, duration, bounce rate."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    sessions: defaultdict = defaultdict(list)

    for e in events():
        if _parse_ts(e["ts"]) >= cutoff:
            sessions[e["session_id"]].append(e)

    depths = []
    durations = []
    bounces = 0

    for sid, evts in sessions.items():
        depth = len(evts)
        depths.append(depth)
        if depth == 1:
            bounces += 1

        timestamps = sorted(_parse_ts(e["ts"]) for e in evts)
        if len(timestamps) > 1:
            duration = (timestamps[-1] - timestamps[0]).total_seconds()
            durations.append(duration)

    total_sessions = len(sessions)
    return {
        "period_days": days,
        "total_sessions": total_sessions,
        "avg_depth": round(sum(depths) / total_sessions, 2) if total_sessions else 0,
        "bounce_rate_pct": round(bounces / total_sessions * 100, 2) if total_sessions else 0,
        # Bug: avg_duration excludes single-event sessions (no duration to compute),
        # artificially inflating the average engagement time.
        "avg_duration_seconds": round(sum(durations) / len(durations), 2) if durations else 0,
    }


@router.get("/users/{user_id}/journey")
async def user_journey(
    user_id: str,
    days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(get_current_user),
):
    """
    Returns the full event history for a user.
    Bug: any authenticated user can view any other user's full browsing
    and interaction history — no own-or-admin guard.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    journey = [
        e for e in events()
        if e.get("user_id") == user_id and _parse_ts(e["ts"]) >= cutoff
    ]
    journey.sort(key=lambda e: e["ts"])
    return {
        "user_id": user_id,
        "period_days": days,
        "event_count": len(journey),
        "journey": journey,   # raw events including IP and user_agent
    }


@router.delete("/events/purge")
async def purge_events(
    older_than_days: int = Query(90, ge=1),
    dry_run: bool = True,
    _: dict = Depends(require_admin),
):
    """
    Purge events older than N days.
    Bug: dry_run defaults to True (safe), but the query parameter name is
    misleading — passing dry_run=false (lowercase) is not parsed as a boolean
    False by FastAPI's query coercion; it evaluates to the string "false" which
    is truthy, so the purge never actually runs when called with dry_run=false.
    Callers must pass dry_run=False (capital F) or dry_run=0.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    store = events()
    to_remove = [e for e in store if _parse_ts(e["ts"]) < cutoff]

    if dry_run:
        return {"dry_run": True, "would_delete": len(to_remove)}

    for e in to_remove:
        store.remove(e)

    return {"dry_run": False, "deleted": len(to_remove)}
