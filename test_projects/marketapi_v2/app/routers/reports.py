from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query

from app.auth import require_vendor_or_admin
from app.store import orders, products

router = APIRouter(prefix="/reports", tags=["Reports"])
logger = logging.getLogger("marketapi.reports")


@router.get("/sales/summary")
async def sales_summary(_: dict = Depends(require_vendor_or_admin)):
    """Aggregate revenue, order count and average order value."""
    all_orders = [
        o for o in orders().values() if o["status"] not in ("cancelled", "refunded")
    ]

    total_revenue = sum(o["total_amount"] for o in all_orders)
    order_count = len(all_orders)
    avg_order_value = total_revenue / order_count if order_count else 0.0

    # Floating-point accumulation without rounding — small errors compound
    revenue_by_status: dict[str, float] = defaultdict(float)
    for o in orders().values():
        revenue_by_status[o["status"]] += o["total_amount"]

    return {
        "total_revenue": total_revenue,          # raw float, not rounded
        "order_count": order_count,
        "avg_order_value": avg_order_value,
        "revenue_by_status": dict(revenue_by_status),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/sales/by-category")
async def revenue_by_category(_: dict = Depends(require_vendor_or_admin)):
    prods = products()
    revenue: dict[str, float] = defaultdict(float)
    units: dict[str, int] = defaultdict(int)

    for order in orders().values():
        if order["status"] in ("cancelled", "refunded"):
            continue
        for item in order["items"]:
            prod = prods.get(item["product_id"])
            category = prod["category"] if prod else "unknown"
            revenue[category] += item["unit_price"] * item["quantity"]
            units[category] += item["quantity"]

    return {
        cat: {"revenue": revenue[cat], "units_sold": units[cat]}
        for cat in set(revenue) | set(units)
    }


@router.get("/products/top")
async def top_products(
    limit: int = Query(10, ge=1, le=50),
    _: dict = Depends(require_vendor_or_admin),
):
    """Returns top-selling products by units sold."""
    unit_counts: dict[str, int] = defaultdict(int)

    for order in orders().values():
        if order["status"] in ("cancelled", "refunded"):
            continue
        for item in order["items"]:
            unit_counts[item["product_id"]] += item["quantity"]

    ranked = sorted(unit_counts.items(), key=lambda x: x[1], reverse=True)[:limit]
    prods = products()

    return [
        {
            "product_id": pid,
            "name": prods[pid]["name"] if pid in prods else "Unknown",
            "units_sold": count,
            "revenue": count * (prods[pid]["price"] if pid in prods else 0),
        }
        for pid, count in ranked
    ]


@router.get("/orders/timeline")
async def orders_timeline(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    _: dict = Depends(require_vendor_or_admin),
):
    """
    Paginated order timeline for dashboards.

    Off-by-one bug: offset uses `page` (1-based) without subtracting 1,
    so page=1 skips the first `page_size` records and page=0 would be correct
    (but page=0 is blocked by ge=1 on the Query param).
    """
    all_orders = sorted(
        orders().values(), key=lambda o: o["created_at"], reverse=True
    )

    if status:
        all_orders = [o for o in all_orders if o["status"] == status]

    # Bug: should be (page - 1) * page_size
    offset = page * page_size
    page_data = all_orders[offset : offset + page_size]

    return {
        "page": page,
        "page_size": page_size,
        "total": len(all_orders),
        "items": [
            {
                "order_id": o["order_id"],
                "user_id": o["user_id"],
                "total_amount": o["total_amount"],
                "status": o["status"],
                "created_at": o["created_at"].isoformat(),
            }
            for o in page_data
        ],
    }


@router.get("/inventory/low-stock")
async def low_stock_alerts(
    threshold: int = Query(10, ge=0),
    _: dict = Depends(require_vendor_or_admin),
):
    """Products with stock at or below the threshold."""
    at_risk = [
        {
            "product_id": p["product_id"],
            "name": p["name"],
            "sku": p["sku"],
            "stock": p["stock"],
            "category": p["category"],
        }
        for p in products().values()
        if p.get("is_active", True) and p["stock"] <= threshold
    ]
    at_risk.sort(key=lambda p: p["stock"])
    return {"threshold": threshold, "count": len(at_risk), "products": at_risk}
