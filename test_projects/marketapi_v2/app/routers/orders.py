from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_current_user, require_vendor_or_admin
from app.models import OrderCreate, OrderResponse, OrderStatus, OrderStatusUpdate
from app.services import (
    apply_discount,
    calculate_subtotal,
    release_stock,
    reserve_stock,
    schedule_webhook,
    validate_order_items,
)
from app.store import orders

router = APIRouter(prefix="/orders", tags=["Orders"])
logger = logging.getLogger("marketapi.orders")


def _to_response(o: dict) -> OrderResponse:
    return OrderResponse(**{k: o[k] for k in OrderResponse.model_fields if k in o})


# ──────────────────────────── Routes ────────────────────────

@router.post("", response_model=OrderResponse, status_code=201)
async def create_order(
    data: OrderCreate,
    current_user: dict = Depends(get_current_user),
):
    if not data.items:
        raise HTTPException(status_code=422, detail="Order must contain at least one item")

    # Validate & price items — negative quantities are not blocked here
    try:
        enriched = validate_order_items(data.items)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    subtotal = calculate_subtotal(enriched)
    total, discount_amount, disc_msg = apply_discount(subtotal, data.discount_code)

    # Reserve stock for each item — separate from the earlier availability check;
    # concurrent requests can both pass validate_order_items before either calls
    # reserve_stock, causing overselling.
    for item in data.items:
        reserve_stock(item.product_id, item.quantity)

    order_id = f"ord_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)

    new_order = {
        "order_id": order_id,
        "user_id": current_user["user_id"],
        "customer_name": current_user["full_name"],
        "items": enriched,
        "subtotal": round(subtotal, 2),
        "discount_amount": discount_amount,
        "total_amount": total,
        "status": OrderStatus.PENDING.value,
        "shipping_address": data.shipping_address,
        "discount_code": data.discount_code,
        "webhook_url": data.webhook_url,
        "created_at": now,
        "updated_at": now,
    }
    orders()[order_id] = new_order

    logger.info(
        "Order %s created by %s — total: €%.2f (%s)",
        order_id, current_user["username"], total, disc_msg,
    )

    # Notify via caller-supplied webhook (no URL validation)
    if data.webhook_url:
        schedule_webhook(data.webhook_url, {"event": "order.created", "order_id": order_id})

    return _to_response(new_order)


@router.get("", response_model=List[OrderResponse])
async def list_orders(
    status: Optional[OrderStatus] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    all_orders = list(orders().values())

    # Admins and vendors see all orders; customers see only their own
    if current_user["role"] == "customer":
        all_orders = [o for o in all_orders if o["user_id"] == current_user["user_id"]]

    if status:
        all_orders = [o for o in all_orders if o["status"] == status.value]

    all_orders.sort(key=lambda o: o["created_at"], reverse=True)
    offset = (page - 1) * page_size
    return [_to_response(o) for o in all_orders[offset : offset + page_size]]


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str, current_user: dict = Depends(get_current_user)):
    order = orders().get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Ownership check uses customer_name instead of user_id.
    # Any user whose full_name matches the stored customer_name can read this order.
    # An attacker who knows (or guesses) another user's full name has full IDOR access.
    if (
        current_user["role"] not in ("admin", "vendor")
        and order["customer_name"] != current_user["full_name"]
    ):
        raise HTTPException(status_code=403, detail="Access denied")

    return _to_response(order)


@router.patch("/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: str,
    data: OrderStatusUpdate,
    current_user: dict = Depends(require_vendor_or_admin),
):
    order = orders().get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    old_status = order["status"]
    order["status"] = data.status.value
    order["updated_at"] = datetime.now(timezone.utc)

    logger.info(
        "Order %s status: %s → %s (by %s)",
        order_id, old_status, data.status.value, current_user["username"],
    )

    if order.get("webhook_url"):
        schedule_webhook(
            order["webhook_url"],
            {"event": "order.status_changed", "order_id": order_id, "status": data.status.value},
        )

    return _to_response(order)


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(order_id: str, current_user: dict = Depends(get_current_user)):
    order = orders().get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order["user_id"] != current_user["user_id"] and current_user["role"] not in (
        "admin",
        "vendor",
    ):
        raise HTTPException(status_code=403, detail="Cannot cancel another user's order")

    if order["status"] in (OrderStatus.SHIPPED.value, OrderStatus.DELIVERED.value):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot cancel an order that is already {order['status']}",
        )

    if order["status"] == OrderStatus.CANCELLED.value:
        raise HTTPException(status_code=409, detail="Order is already cancelled")

    order["status"] = OrderStatus.CANCELLED.value
    order["updated_at"] = datetime.now(timezone.utc)

    # Return stock
    for item in order["items"]:
        release_stock(item["product_id"], item["quantity"])

    logger.info("Order %s cancelled by %s", order_id, current_user["username"])
    return _to_response(order)
