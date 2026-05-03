from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth import create_access_token, get_current_user, require_admin
from app.store import audit_log, discount_codes, orders, products, users

router = APIRouter(prefix="/admin", tags=["Admin"])
logger = logging.getLogger("marketapi.admin")


# ──────────────────────────── Audit helpers ────────────────────

def _record(action: str, actor: str, target: str, detail: str = "") -> None:
    audit_log().append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "actor": actor,
            "target": target,
            "detail": detail,
        }
    )


# ──────────────────────────── Models ────────────────────────

class BulkPriceUpdate(BaseModel):
    product_ids: List[str]
    adjustment_type: str    # "percentage" | "fixed"
    adjustment_value: float # positive = increase, negative = decrease


class DiscountCodeCreate(BaseModel):
    code: str
    type: str
    value: Optional[float] = None
    percentage: Optional[float] = None
    fixed: Optional[float] = None
    min_order: float = 0.0
    uses: int = 100
    description: str = ""


class ImpersonateRequest(BaseModel):
    target_user_id: str
    reason: str


# ──────────────────────────── Routes ────────────────────────

@router.get("/audit-log")
async def get_audit_log(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    _: dict = Depends(require_admin),
):
    log = audit_log()
    offset = (page - 1) * page_size
    return {
        "total": len(log),
        "page": page,
        "items": log[offset : offset + page_size],
    }


@router.post("/products/bulk-price-update")
async def bulk_price_update(
    data: BulkPriceUpdate,
    current_user: dict = Depends(require_admin),
):
    """
    Applies a price adjustment to a list of products.
    Bugs:
    1. No upper/lower bound on adjustment_value — a -100% adjustment sets prices to 0
       or negative (negative prices possible if adjustment_value < -100 for percentage).
    2. No limit on product_ids list size — 10 000 product IDs in one request is valid,
       causing a long-running loop with no timeout (DoS vector).
    3. adjustment_type is a free string; unknown types silently skip adjustment.
    """
    if not data.product_ids:
        raise HTTPException(status_code=422, detail="product_ids cannot be empty")

    prods = products()
    updated = []
    skipped = []

    for pid in data.product_ids:
        prod = prods.get(pid)
        if not prod:
            skipped.append(pid)
            continue

        old_price = prod["price"]
        if data.adjustment_type == "percentage":
            prod["price"] = old_price * (1 + data.adjustment_value / 100)
        elif data.adjustment_type == "fixed":
            prod["price"] = old_price + data.adjustment_value
        # Unknown type: silent no-op

        updated.append(
            {"product_id": pid, "old_price": old_price, "new_price": prod["price"]}
        )

    _record(
        "bulk_price_update",
        current_user["username"],
        f"{len(updated)} products",
        f"type={data.adjustment_type}, value={data.adjustment_value}",
    )
    return {"updated": updated, "skipped": skipped}


@router.get("/export/users")
async def export_users(current_user: dict = Depends(require_admin)):
    """
    Full user export for compliance/backup purposes.
    Bug: includes hashed_password in the export payload.
    Although bcrypt hashes are not reversible in practice, exporting them
    allows offline cracking attacks and violates least-privilege principles.
    Also: no pagination — dumps every user in one response (DoS for large datasets).
    """
    _record("export_users", current_user["username"], "all_users")
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(users()),
        "users": list(users().values()),  # hashed_password included
    }


@router.get("/export/orders")
async def export_orders(
    since: Optional[str] = None,
    current_user: dict = Depends(require_admin),
):
    """Export all orders. No pagination — full table scan in one shot."""
    all_orders = list(orders().values())

    if since:
        try:
            since_dt = datetime.fromisoformat(since)
            all_orders = [o for o in all_orders if o["created_at"] >= since_dt]
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format for 'since'")

    _record("export_orders", current_user["username"], f"{len(all_orders)} orders")
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "count": len(all_orders),
        "orders": all_orders,
    }


@router.post("/impersonate")
async def impersonate_user(
    data: ImpersonateRequest,
    current_user: dict = Depends(get_current_user),  # Bug: uses get_current_user not require_admin
):
    """
    Generates a short-lived access token for the target user.
    Intended as an admin-only support tool.
    Bug: depends on get_current_user instead of require_admin.
    Any authenticated user (including customers) can impersonate any other user
    as long as they know the target's user_id.
    """
    target = users().get(data.target_user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found")

    if not target.get("is_active"):
        raise HTTPException(status_code=400, detail="Cannot impersonate a deactivated user")

    from datetime import timedelta

    token = create_access_token(
        {"sub": target["user_id"], "role": target["role"], "impersonated_by": current_user["user_id"]},
        expires_delta=timedelta(minutes=15),
    )

    _record(
        "impersonate",
        current_user["username"],
        target["username"],
        data.reason,
    )
    logger.warning(
        "Impersonation token issued: %s → %s (reason: %s)",
        current_user["username"],
        target["username"],
        data.reason,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 900,
        "target_user": target["username"],
        "warning": "This token grants full access as the target user.",
    }


@router.post("/discount-codes")
async def create_discount_code(
    data: DiscountCodeCreate,
    current_user: dict = Depends(require_admin),
):
    codes = discount_codes()
    code_key = data.code.upper()

    if code_key in codes:
        raise HTTPException(status_code=409, detail="Discount code already exists")

    new_code: dict = {
        "type": data.type,
        "min_order": data.min_order,
        "uses_left": data.uses,
        "description": data.description,
    }

    if data.type in ("percentage", "fixed"):
        if data.value is None:
            raise HTTPException(status_code=422, detail="'value' required for this discount type")
        new_code["value"] = data.value
    elif data.type == "combo":
        new_code["percentage"] = data.percentage or 0.0
        new_code["fixed"] = data.fixed or 0.0

    codes[code_key] = new_code
    _record("create_discount_code", current_user["username"], code_key)
    return {"code": code_key, **new_code}


@router.delete("/discount-codes/{code}")
async def delete_discount_code(code: str, current_user: dict = Depends(require_admin)):
    codes = discount_codes()
    code_key = code.upper()

    if code_key not in codes:
        raise HTTPException(status_code=404, detail="Discount code not found")

    del codes[code_key]
    _record("delete_discount_code", current_user["username"], code_key)
    return {"deleted": code_key}


@router.get("/stats/platform")
async def platform_stats(current_user: dict = Depends(require_admin)):
    """Quick platform-level counters."""
    from app.store import carts, reviews

    all_orders = list(orders().values())
    active_orders = [o for o in all_orders if o["status"] not in ("cancelled", "refunded")]

    return {
        "users": {
            "total": len(users()),
            "active": sum(1 for u in users().values() if u["is_active"]),
        },
        "products": {
            "total": len(products()),
            "active": sum(1 for p in products().values() if p.get("is_active", True)),
            "out_of_stock": sum(
                1 for p in products().values() if p.get("is_active", True) and p["stock"] == 0
            ),
        },
        "orders": {
            "total": len(all_orders),
            "active": len(active_orders),
            "gross_revenue": sum(o["total_amount"] for o in active_orders),
        },
        "reviews": {"total": len(reviews())},
        "carts": {
            "with_items": sum(1 for c in carts().values() if c["items"]),
        },
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
