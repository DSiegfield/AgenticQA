from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth import get_current_user, require_vendor_or_admin
from app.store import orders, products, shipments

router = APIRouter(prefix="/shipping", tags=["Shipping"])
logger = logging.getLogger("marketapi.shipping")


# ──────────────────────────── Carriers & Rates ───────────────────────

CARRIERS = {
    "CTT": {
        "name": "CTT Expresso",
        "base_rate": 3.90,
        "rate_per_kg": 1.20,
        "max_weight_kg": 30.0,
        "express_surcharge": 2.50,
        "transit_days": {"standard": 3, "express": 1},
    },
    "DHL": {
        "name": "DHL Express",
        "base_rate": 8.50,
        "rate_per_kg": 2.10,
        "max_weight_kg": 70.0,
        "express_surcharge": 5.00,
        "transit_days": {"standard": 2, "express": 1},
    },
    "GLS": {
        "name": "GLS Portugal",
        "base_rate": 4.50,
        "rate_per_kg": 1.50,
        "max_weight_kg": 40.0,
        "express_surcharge": 3.00,
        "transit_days": {"standard": 2, "express": 1},
    },
    "CHRONOPOST": {
        "name": "Chronopost",
        "base_rate": 6.00,
        "rate_per_kg": 1.80,
        "max_weight_kg": 30.0,
        "express_surcharge": 4.50,
        "transit_days": {"standard": 2, "express": 1},
    },
}


# ──────────────────────────── Models ────────────────────────────────

class ShippingQuoteRequest(BaseModel):
    destination_postcode: str
    weight_kg: float
    carrier: Optional[str] = None   # if None, quote all carriers
    express: bool = False


class ShipmentCreate(BaseModel):
    order_id: str
    carrier: str
    service: str = "standard"      # "standard" | "express"
    weight_kg: Optional[float] = None  # if None, auto-calculated from order items


class TrackingWebhookUpdate(BaseModel):
    """Simulates an inbound carrier webhook updating tracking status."""
    tracking_number: str
    carrier_secret: str             # shared secret for carrier→us auth
    new_status: str
    event_description: str
    location: str


# ──────────────────────────── Helpers ───────────────────────────────

def _calculate_rate(carrier_key: str, weight_kg: float, express: bool) -> dict:
    c = CARRIERS[carrier_key]
    base = c["base_rate"] + (weight_kg * c["rate_per_kg"])
    if express:
        base += c["express_surcharge"]
    days = c["transit_days"]["express" if express else "standard"]
    return {
        "carrier": carrier_key,
        "carrier_name": c["name"],
        "service": "express" if express else "standard",
        "rate": round(base, 2),
        "currency": "EUR",
        "estimated_transit_days": days,
        "estimated_delivery": (
            datetime.now(timezone.utc) + timedelta(days=days)
        ).strftime("%Y-%m-%d"),
    }


def _order_weight(order_id: str) -> float:
    """
    Auto-calculates total shipment weight from order line items.
    Bug: uses product weight_kg field which can be None for some products.
    When None, the expression `prod.get("weight_kg") or 0.5` uses the fallback 0.5 kg,
    but this silently under-reports weight for products that genuinely weigh less than 0.5 kg,
    causing carriers to charge for incorrect weight brackets.
    Also: multiplies by quantity but does not cap at carrier max_weight_kg — a large
    order can generate a shipment that exceeds every carrier's limit with no error raised.
    """
    order = orders().get(order_id)
    if not order:
        raise ValueError(f"Order {order_id!r} not found")

    prods = products()
    total = 0.0
    for item in order["items"]:
        prod = prods.get(item["product_id"])
        weight = (prod.get("weight_kg") or 0.5) if prod else 0.5
        total += weight * item["quantity"]

    return round(total, 3)


# ──────────────────────────── Routes ────────────────────────────────

@router.post("/quotes")
async def get_shipping_quotes(data: ShippingQuoteRequest):
    """
    Returns shipping rates for one or all carriers.
    No auth required — publicly callable.
    Bug: negative weight_kg is accepted and produces nonsensical negative rates,
    which could cause a cart total to go negative when shipping cost is included.
    """
    if data.weight_kg <= 0:
        # No guard — negative weight silently produces negative shipping costs
        pass

    carrier_keys = [data.carrier.upper()] if data.carrier else list(CARRIERS.keys())
    available = []

    for key in carrier_keys:
        if key not in CARRIERS:
            raise HTTPException(status_code=400, detail=f"Unknown carrier: {key!r}")
        c = CARRIERS[key]
        if data.weight_kg > c["max_weight_kg"]:
            continue   # silently omit; no error to caller
        available.append(_calculate_rate(key, data.weight_kg, data.express))

    return {
        "destination_postcode": data.destination_postcode,
        "weight_kg": data.weight_kg,
        "quotes": available,
    }


@router.post("", status_code=201)
async def create_shipment(
    data: ShipmentCreate,
    current_user: dict = Depends(require_vendor_or_admin),
):
    order = orders().get(data.order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order["status"] not in ("confirmed", "processing"):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot ship an order with status '{order['status']}'",
        )

    carrier_key = data.carrier.upper()
    if carrier_key not in CARRIERS:
        raise HTTPException(status_code=400, detail=f"Unknown carrier: {carrier_key!r}")

    # Resolve weight
    try:
        weight = data.weight_kg if data.weight_kg is not None else _order_weight(data.order_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Generate tracking number
    # Bug: deterministic from order_id + carrier — not truly unique.
    # Two calls with the same order_id + carrier produce the same tracking number.
    raw = f"{data.order_id}:{carrier_key}".encode()
    tracking = hashlib.sha1(raw).hexdigest()[:12].upper()   # noqa: S324

    shipment_id = f"ship_{uuid.uuid4().hex[:8]}"
    carrier_info = CARRIERS[carrier_key]
    transit_days = carrier_info["transit_days"].get(data.service, 3)

    new_shipment = {
        "shipment_id": shipment_id,
        "order_id": data.order_id,
        "carrier": carrier_key,
        "carrier_name": carrier_info["name"],
        "tracking_number": tracking,
        "service": data.service,
        "status": "created",
        "origin": "Lisboa, PT",
        "destination": order["shipping_address"],
        "weight_kg": weight,
        "events": [
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "location": "Lisboa Hub",
                "description": "Shipment created — awaiting pickup",
            }
        ],
        "estimated_delivery": (
            datetime.now(timezone.utc) + timedelta(days=transit_days)
        ).strftime("%Y-%m-%d"),
        "label_url": f"/api/v1/shipping/{shipment_id}/label",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    shipments()[shipment_id] = new_shipment

    # Advance order status
    order["status"] = "shipped"
    order["updated_at"] = datetime.now(timezone.utc)

    logger.info(
        "Shipment %s created for order %s via %s (tracking: %s)",
        shipment_id, data.order_id, carrier_key, tracking,
    )
    return new_shipment


@router.get("/{shipment_id}")
async def get_shipment(shipment_id: str, _: dict = Depends(get_current_user)):
    s = shipments().get(shipment_id)
    if not s:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return s


@router.get("/order/{order_id}", response_model=List[dict])
async def get_order_shipments(order_id: str, _: dict = Depends(get_current_user)):
    return [s for s in shipments().values() if s["order_id"] == order_id]


@router.get("/track/{tracking_number}")
async def track_by_number(tracking_number: str):
    """
    Public tracking endpoint — no auth required.
    Bug: returns the full shipment dict including internal fields
    (shipment_id, order_id, label_url) that should not be public.
    An unauthenticated caller who knows any tracking number gets full order metadata.
    """
    for s in shipments().values():
        if s["tracking_number"].upper() == tracking_number.upper():
            return s  # full internal dict exposed

    raise HTTPException(status_code=404, detail="Tracking number not found")


@router.post("/webhook/carrier-update")
async def carrier_tracking_update(data: TrackingWebhookUpdate):
    """
    Inbound webhook from carrier — updates tracking status.
    Bug: carrier_secret is compared with a hardcoded string using plain == (timing-safe
    comparison should use hmac.compare_digest). The secret itself is also in plaintext
    in the source code and is the same for all carriers.
    """
    CARRIER_WEBHOOK_SECRET = "carrier-webhook-secret-2024"   # noqa: S105

    if data.carrier_secret != CARRIER_WEBHOOK_SECRET:
        raise HTTPException(status_code=401, detail="Invalid carrier secret")

    target = None
    for s in shipments().values():
        if s["tracking_number"].upper() == data.tracking_number.upper():
            target = s
            break

    if not target:
        raise HTTPException(status_code=404, detail="Tracking number not found")

    target["status"] = data.new_status
    target["events"].append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "location": data.location,
            "description": data.event_description,
        }
    )

    logger.info(
        "Carrier update for %s: %s — %s",
        data.tracking_number, data.new_status, data.event_description,
    )
    return {"updated": target["shipment_id"], "status": data.new_status}


@router.get("")
async def list_shipments(
    status: Optional[str] = None,
    carrier: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    _: dict = Depends(require_vendor_or_admin),
):
    all_shipments = list(shipments().values())

    if status:
        all_shipments = [s for s in all_shipments if s["status"] == status]
    if carrier:
        all_shipments = [s for s in all_shipments if s["carrier"] == carrier.upper()]

    offset = (page - 1) * page_size
    return {
        "total": len(all_shipments),
        "page": page,
        "items": all_shipments[offset : offset + page_size],
    }
