from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.services import apply_discount
from app.store import carts, discount_codes, products

router = APIRouter(prefix="/cart", tags=["Cart"])
logger = logging.getLogger("marketapi.cart")


# ──────────────────────────── Models ────────────────────────

class CartItemAdd(BaseModel):
    product_id: str
    quantity: int       # no ge=1 — zero/negative allowed


class CartItemUpdate(BaseModel):
    quantity: int       # no ge=1


class CartPreviewRequest(BaseModel):
    discount_code: Optional[str] = None


# ──────────────────────────── Helpers ────────────────────────

def _build_cart_summary(cart: dict, discount_code: Optional[str] = None) -> dict:
    """
    Resolves current prices for all cart items and computes totals.
    Does NOT check live stock — items may be out-of-stock at checkout time.
    """
    prods = products()
    line_items = []
    subtotal = 0.0

    for item in cart["items"]:
        prod = prods.get(item["product_id"])
        if not prod or not prod.get("is_active", True):
            continue
        line_price = prod["price"] * item["quantity"]
        subtotal += line_price
        line_items.append(
            {
                "product_id": item["product_id"],
                "name": prod["name"],
                "quantity": item["quantity"],
                "unit_price": prod["price"],
                "line_total": round(line_price, 2),
                "in_stock": prod["stock"] >= item["quantity"],
            }
        )

    applied_code = discount_code or cart.get("applied_discount")
    total, discount_amount, disc_msg = apply_discount(subtotal, applied_code)

    return {
        "cart_id": cart["cart_id"],
        "items": line_items,
        "item_count": sum(i["quantity"] for i in cart["items"]),
        "subtotal": round(subtotal, 2),
        "discount_code": applied_code,
        "discount_amount": discount_amount,
        "total": total,
        "discount_message": disc_msg,
    }


# ──────────────────────────── Routes ────────────────────────

@router.get("")
async def get_cart(current_user: dict = Depends(get_current_user)):
    cart = carts().get(current_user["user_id"])
    if not cart:
        return {
            "cart_id": current_user["user_id"],
            "items": [],
            "item_count": 0,
            "subtotal": 0.0,
            "total": 0.0,
        }
    return _build_cart_summary(cart)


@router.post("/items", status_code=201)
async def add_item(data: CartItemAdd, current_user: dict = Depends(get_current_user)):
    prod = products().get(data.product_id)
    if not prod or not prod.get("is_active", True):
        raise HTTPException(status_code=404, detail="Product not found")

    store = carts()
    uid = current_user["user_id"]
    now = datetime.now(timezone.utc)

    if uid not in store:
        store[uid] = {
            "cart_id": uid,
            "user_id": uid,
            "items": [],
            "applied_discount": None,
            "created_at": now,
            "updated_at": now,
        }

    cart = store[uid]
    # Merge if product already in cart
    for item in cart["items"]:
        if item["product_id"] == data.product_id:
            item["quantity"] += data.quantity   # can go negative if data.quantity < 0
            cart["updated_at"] = now
            return _build_cart_summary(cart)

    cart["items"].append({"product_id": data.product_id, "quantity": data.quantity})
    cart["updated_at"] = now
    return _build_cart_summary(cart)


@router.patch("/items/{product_id}")
async def update_item(
    product_id: str,
    data: CartItemUpdate,
    current_user: dict = Depends(get_current_user),
):
    cart = carts().get(current_user["user_id"])
    if not cart:
        raise HTTPException(status_code=404, detail="Cart is empty")

    for item in cart["items"]:
        if item["product_id"] == product_id:
            if data.quantity <= 0:
                # Remove the item
                cart["items"].remove(item)
            else:
                item["quantity"] = data.quantity
            cart["updated_at"] = datetime.now(timezone.utc)
            return _build_cart_summary(cart)

    raise HTTPException(status_code=404, detail="Item not in cart")


@router.delete("/items/{product_id}", status_code=204)
async def remove_item(product_id: str, current_user: dict = Depends(get_current_user)):
    cart = carts().get(current_user["user_id"])
    if not cart:
        raise HTTPException(status_code=404, detail="Cart is empty")

    before = len(cart["items"])
    cart["items"] = [i for i in cart["items"] if i["product_id"] != product_id]

    if len(cart["items"]) == before:
        raise HTTPException(status_code=404, detail="Item not found in cart")

    cart["updated_at"] = datetime.now(timezone.utc)


@router.delete("", status_code=204)
async def clear_cart(current_user: dict = Depends(get_current_user)):
    store = carts()
    uid = current_user["user_id"]
    if uid in store:
        store[uid]["items"] = []
        store[uid]["applied_discount"] = None
        store[uid]["updated_at"] = datetime.now(timezone.utc)


@router.post("/preview")
async def preview_cart(
    data: CartPreviewRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Returns a pricing preview with an optional discount code.
    Bug: calls apply_discount which decrements discount code uses_left
    even though no order is placed — discount codes bleed uses on every preview call.
    """
    cart = carts().get(current_user["user_id"])
    if not cart or not cart["items"]:
        raise HTTPException(status_code=400, detail="Cart is empty")

    return _build_cart_summary(cart, discount_code=data.discount_code)


@router.post("/apply-discount")
async def apply_cart_discount(
    data: CartPreviewRequest,
    current_user: dict = Depends(get_current_user),
):
    """Persist a discount code to the cart for use at checkout."""
    cart = carts().get(current_user["user_id"])
    if not cart:
        raise HTTPException(status_code=400, detail="Cart is empty")

    code = data.discount_code
    if code:
        codes = discount_codes()
        if code.upper() not in codes:
            raise HTTPException(status_code=400, detail="Invalid discount code")

    cart["applied_discount"] = code.upper() if code else None
    cart["updated_at"] = datetime.now(timezone.utc)
    return {"applied_discount": cart["applied_discount"]}
