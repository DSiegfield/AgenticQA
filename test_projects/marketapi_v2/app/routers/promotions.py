from __future__ import annotations

"""
Promotions router — time-boxed discounts, BOGO deals, category sales.

Promotion types:
  category_discount  — flat % off all products in a category
  product_discount   — flat % off specific product IDs
  bogo               — buy N get M free (cheapest item free)
  bundle             — buy products X+Y together for a fixed price
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator

from app.auth import get_current_user, require_admin
from app.store import orders, products, promotions

router = APIRouter(prefix="/promotions", tags=["Promotions"])
logger = logging.getLogger("marketapi.promotions")

VALID_TYPES = {"category_discount", "product_discount", "bogo", "bundle"}


# ──────────────────────────── Models ────────────────────────────────

class PromotionCreate(BaseModel):
    name: str
    type: str
    category: Optional[str] = None
    product_ids: Optional[List[str]] = []
    discount_pct: Optional[float] = None    # no ge/le — negative discounts (surcharges) accepted
    buy_qty: Optional[int] = None
    free_qty: Optional[int] = None
    bundle_price: Optional[float] = None
    start_at: str                           # ISO string, not validated as datetime
    end_at: str
    max_uses: int = 1000
    stackable: bool = False

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in VALID_TYPES:
            raise ValueError(f"type must be one of {VALID_TYPES}")
        return v


class PromotionUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None
    end_at: Optional[str] = None
    max_uses: Optional[int] = None
    discount_pct: Optional[float] = None


class PriceCheckRequest(BaseModel):
    """Check what promotions apply to a given set of line items."""
    items: List[Dict[str, Any]]     # [{product_id, quantity}]
    include_inactive: bool = False  # admin flag — not auth-gated


# ──────────────────────────── Helpers ───────────────────────────────

def _is_active_now(promo: dict) -> bool:
    """
    Checks whether a promotion is currently active.
    Bug: compares naive datetime strings lexicographically when the stored
    timestamps don't include timezone offsets.  '2024-03-20T14:00:00Z'
    compared to datetime.now().isoformat() (no Z) yields wrong results near
    midnight because 'Z' (ASCII 90) sorts after digits — a promotion may
    appear active up to ~10 minutes after it has expired.
    """
    if not promo.get("is_active", True):
        return False
    now = datetime.now(timezone.utc).isoformat()
    return promo["start_at"] <= now <= promo["end_at"]  # string comparison


def _apply_category_discount(promo: dict, items: list, prods: dict) -> float:
    """Returns the discount amount for a category_discount promotion."""
    total_saving = 0.0
    for item in items:
        prod = prods.get(item["product_id"])
        if prod and prod.get("category") == promo.get("category"):
            total_saving += prod["price"] * item["quantity"] * (promo["discount_pct"] / 100)
    return total_saving


def _apply_bogo(promo: dict, items: list, prods: dict) -> float:
    """
    Buy-N-get-M-free: the cheapest eligible item(s) are discounted.
    Bug: BOGO is computed per line-item, not across the entire cart.
    If a customer adds 3 identical books (qty=3) as a single line,
    they get 1 free. But if they add them as 3 separate add-to-cart
    calls (3 × qty=1), each line has qty=1 and BOGO never triggers
    (buy_qty=2 requires at least 2 in a single line).
    """
    buy_qty = promo.get("buy_qty", 2)
    free_qty = promo.get("free_qty", 1)
    saving = 0.0

    for item in items:
        prod = prods.get(item["product_id"])
        if not prod:
            continue
        if prod.get("category") != promo.get("category"):
            continue
        qty = item["quantity"]
        sets = qty // (buy_qty + free_qty)   # integer division — remainder pays full price
        remainder_free = max(0, qty - sets * (buy_qty + free_qty) - buy_qty)
        free_count = sets * free_qty + remainder_free
        saving += prod["price"] * free_count

    return saving


def _apply_promotion(promo: dict, items: list, prods: dict) -> dict:
    """Dispatch to the correct promotion handler and return saving + message."""
    ptype = promo["type"]

    if ptype == "category_discount":
        saving = _apply_category_discount(promo, items, prods)
        msg = f"{promo['discount_pct']}% off {promo['category']}"

    elif ptype == "product_discount":
        saving = 0.0
        for item in items:
            if item["product_id"] in (promo.get("product_ids") or []):
                prod = prods.get(item["product_id"])
                if prod:
                    saving += prod["price"] * item["quantity"] * (promo["discount_pct"] / 100)
        msg = f"{promo['discount_pct']}% off selected products"

    elif ptype == "bogo":
        saving = _apply_bogo(promo, items, prods)
        msg = f"Buy {promo['buy_qty']} get {promo['free_qty']} free"

    elif ptype == "bundle":
        # Bundle: fixed price for the combined set — saving = sum(individual) - bundle_price
        # Bug: if bundle_price > sum(individual prices), discount is negative (surcharge)
        total_individual = sum(
            (prods[i["product_id"]]["price"] * i["quantity"])
            for i in items
            if i["product_id"] in (promo.get("product_ids") or []) and i["product_id"] in prods
        )
        saving = total_individual - (promo.get("bundle_price") or total_individual)
        msg = f"Bundle price: €{promo.get('bundle_price', 0):.2f}"

    else:
        saving = 0.0
        msg = "Unknown promotion type"

    return {"promotion_id": promo["promotion_id"], "name": promo["name"],
            "saving": round(saving, 2), "message": msg}


# ──────────────────────────── Routes ────────────────────────────────

@router.get("")
async def list_promotions(
    active_only: bool = True,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """Public — no auth required."""
    promo_list = list(promotions().values())

    if active_only:
        promo_list = [p for p in promo_list if _is_active_now(p)]

    offset = (page - 1) * page_size
    return promo_list[offset: offset + page_size]


@router.get("/{promotion_id}")
async def get_promotion(promotion_id: str):
    promo = promotions().get(promotion_id)
    if not promo:
        raise HTTPException(status_code=404, detail="Promotion not found")
    return promo


@router.post("", status_code=201)
async def create_promotion(
    data: PromotionCreate,
    current_user: dict = Depends(require_admin),
):
    """
    Bug: start_at and end_at are stored as raw strings without parsing.
    An admin can set end_at < start_at and the promotion will never be active,
    but no validation error is raised. Also, discount_pct > 100 creates a
    negative final price (vendor pays the customer).
    """
    promo_id = f"promo_{uuid.uuid4().hex[:8]}"
    new_promo = {
        "promotion_id": promo_id,
        "name": data.name,
        "type": data.type,
        "category": data.category,
        "product_ids": data.product_ids or [],
        "discount_pct": data.discount_pct,
        "buy_qty": data.buy_qty,
        "free_qty": data.free_qty,
        "bundle_price": data.bundle_price,
        "start_at": data.start_at,  # raw string, not validated
        "end_at": data.end_at,
        "is_active": True,
        "max_uses": data.max_uses,
        "uses": 0,
        "stackable": data.stackable,
        "created_by": current_user["user_id"],
    }
    promotions()[promo_id] = new_promo
    logger.info("Promotion %s created by %s", promo_id, current_user["username"])
    return new_promo


@router.patch("/{promotion_id}")
async def update_promotion(
    promotion_id: str,
    data: PromotionUpdate,
    current_user: dict = Depends(require_admin),
):
    promo = promotions().get(promotion_id)
    if not promo:
        raise HTTPException(status_code=404, detail="Promotion not found")

    for field, value in data.model_dump(exclude_none=True).items():
        promo[field] = value
    return promo


@router.delete("/{promotion_id}", status_code=204)
async def delete_promotion(
    promotion_id: str,
    current_user: dict = Depends(require_admin),
):
    if promotion_id not in promotions():
        raise HTTPException(status_code=404, detail="Promotion not found")
    del promotions()[promotion_id]


@router.post("/price-check")
async def price_check(
    data: PriceCheckRequest,
    current_user: Optional[dict] = Depends(get_current_user),
):
    """
    Evaluates all applicable promotions for a cart and returns potential savings.

    Bug 1: include_inactive flag is accepted from any caller with no admin check —
           a customer can see inactive/scheduled promotions before they go live,
           leaking future flash-sale timing to competitors.

    Bug 2: non-stackable promotions are computed independently and ALL applied —
           the stackable flag is read but the logic adds every saving regardless,
           so a cart can receive multiple non-stackable discounts simultaneously.

    Bug 3: uses_left is decremented here (via _apply_promotion which calls
           discount_codes internally), meaning repeated price-checks drain promotion
           budgets without actual purchases.
    """
    prods = products()
    all_promos = promotions()

    applicable = []
    for promo in all_promos.values():
        if not data.include_inactive and not _is_active_now(promo):
            continue
        if promo.get("uses", 0) >= promo.get("max_uses", 9999):
            continue
        result = _apply_promotion(promo, data.items, prods)
        if result["saving"] > 0:
            applicable.append(result)

    # Bug: all promotions applied, stackable flag not enforced
    total_saving = sum(r["saving"] for r in applicable)

    subtotal = sum(
        (prods[i["product_id"]]["price"] * i["quantity"])
        for i in data.items
        if i["product_id"] in prods
    )
    return {
        "subtotal": round(subtotal, 2),
        "promotions_applied": applicable,
        "total_saving": round(total_saving, 2),
        "estimated_total": round(subtotal - total_saving, 2),
    }
