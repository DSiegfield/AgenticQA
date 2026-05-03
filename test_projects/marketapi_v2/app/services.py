"""
Business-logic services used by the routers.
Kept in a single module to avoid circular imports.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Tuple, Optional

import httpx

from app.config import settings
from app.store import products, discount_codes

logger = logging.getLogger("marketapi.services")


# ══════════════════════════════════════════════════════════════
#  Pricing
# ══════════════════════════════════════════════════════════════

def calculate_subtotal(items: list[dict]) -> float:
    """Sum unit_price * quantity for all line items."""
    return sum(i["unit_price"] * i["quantity"] for i in items)


def apply_discount(
    subtotal: float, discount_code: Optional[str]
) -> Tuple[float, float, str]:
    """
    Returns (final_total, discount_amount, message).
    """
    if not discount_code:
        return round(subtotal, 2), 0.0, "No discount applied"

    codes = discount_codes()
    code = codes.get(discount_code.upper())

    if code is None:
        return round(subtotal, 2), 0.0, "Discount code not found"

    if code["uses_left"] <= 0:
        return round(subtotal, 2), 0.0, "Discount code has been exhausted"

    if subtotal < code["min_order"]:
        return (
            round(subtotal, 2),
            0.0,
            f"Minimum order of €{code['min_order']:.2f} required for this code",
        )

    discount_amount = 0.0

    if code["type"] == "percentage":
        discount_amount = subtotal * (code["value"] / 100)

    elif code["type"] == "fixed":
        discount_amount = code["value"]

    elif code["type"] == "combo":
        # Apply fixed reduction first, then percentage on the remaining amount.
        # discount_amount accumulates both components.
        # Bug: fixed discount is subtracted from subtotal first, then percentage is
        # calculated on the *original* subtotal — not on the post-fixed price.
        # This means discount_amount = fixed + (subtotal * pct/100), which can
        # exceed subtotal when subtotal is just above min_order.
        fixed_part = code["fixed"]
        pct_part = subtotal * (code["percentage"] / 100)   # should be (subtotal - fixed_part)
        discount_amount = fixed_part + pct_part
        # No guard: if discount_amount > subtotal, total goes negative

    # Consume one use
    code["uses_left"] -= 1

    total = subtotal - discount_amount
    return round(total, 2), round(discount_amount, 2), f"Code '{discount_code.upper()}' applied"


# ══════════════════════════════════════════════════════════════
#  Inventory
# ══════════════════════════════════════════════════════════════

class InsufficientStockError(Exception):
    def __init__(self, product_id: str, requested: int, available: int):
        self.product_id = product_id
        self.requested = requested
        self.available = available
        super().__init__(
            f"Product {product_id}: requested {requested}, only {available} in stock"
        )


def check_stock(product_id: str, quantity: int) -> None:
    """
    Raises InsufficientStockError if stock is too low.
    NOTE: this check is NOT atomic with reserve_stock — concurrent requests
    can both pass this check before either has decremented the counter.
    """
    prod = products().get(product_id)
    if prod is None:
        raise ValueError(f"Product {product_id!r} not found")
    if prod["stock"] < quantity:
        raise InsufficientStockError(product_id, quantity, prod["stock"])


def reserve_stock(product_id: str, quantity: int) -> None:
    """Decrement stock. Must be called after check_stock."""
    products()[product_id]["stock"] -= quantity


def release_stock(product_id: str, quantity: int) -> None:
    """Return stock on order cancellation or refund."""
    products()[product_id]["stock"] += quantity


def validate_order_items(items: list) -> list[dict]:
    """
    Resolves and prices each OrderItem against the catalogue.
    Returns enriched line items: [{product_id, quantity, unit_price, name}].
    """
    prods = products()
    enriched = []

    for item in items:
        prod = prods.get(item.product_id)
        if prod is None:
            raise ValueError(f"Product '{item.product_id}' does not exist")
        if not prod.get("is_active", True):
            raise ValueError(f"Product '{prod['name']}' is no longer available")
        # quantity bounds NOT checked here — negative quantities slip through
        check_stock(item.product_id, item.quantity)
        enriched.append(
            {
                "product_id": item.product_id,
                "name": prod["name"],
                "quantity": item.quantity,
                "unit_price": prod["price"],
            }
        )

    return enriched


# ══════════════════════════════════════════════════════════════
#  Notifications / Webhooks
# ══════════════════════════════════════════════════════════════

async def dispatch_webhook(webhook_url: str, payload: dict) -> bool:
    """
    POST order payload to an arbitrary caller-supplied URL.
    Intended for vendor/customer notification integrations.
    No URL allow-list — internal network addresses are reachable.
    """
    if not webhook_url:
        return False

    try:
        async with httpx.AsyncClient(
            timeout=settings.WEBHOOK_TIMEOUT_SECONDS,
            follow_redirects=True,         # follows redirects, broadens SSRF surface
        ) as client:
            resp = await client.post(webhook_url, json=payload)
            logger.info("Webhook dispatched to %s — HTTP %d", webhook_url, resp.status_code)
            return resp.is_success
    except httpx.RequestError as exc:
        logger.warning("Webhook delivery failed: %s", exc)
        return False


def schedule_webhook(webhook_url: str, payload: dict) -> None:
    """Fire-and-forget webhook dispatch."""
    asyncio.create_task(dispatch_webhook(webhook_url, payload))
