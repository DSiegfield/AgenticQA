from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_current_user, require_vendor_or_admin
from app.models import ProductCategory, ProductCreate, ProductResponse, ProductUpdate
from app.store import products

router = APIRouter(prefix="/products", tags=["Products"])
logger = logging.getLogger("marketapi.products")


# ──────────────────────────── Helpers ────────────────────────

def _to_response(p: dict) -> ProductResponse:
    return ProductResponse(**{k: p[k] for k in ProductResponse.model_fields if k in p})


# ──────────────────────────── Routes ────────────────────────

@router.get("", response_model=List[ProductResponse])
async def list_products(
    category: Optional[ProductCategory] = None,
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    in_stock: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    prods = [p for p in products().values() if p.get("is_active", True)]

    if category:
        prods = [p for p in prods if p["category"] == category.value]
    if min_price is not None:
        prods = [p for p in prods if p["price"] >= min_price]
    if max_price is not None:
        prods = [p for p in prods if p["price"] <= max_price]
    if in_stock is not None:
        prods = [p for p in prods if (p["stock"] > 0) == in_stock]

    offset = (page - 1) * page_size
    return [_to_response(p) for p in prods[offset : offset + page_size]]


@router.get("/search", response_model=List[ProductResponse])
async def search_products(
    q: str = Query(..., min_length=1),
    category: Optional[ProductCategory] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """
    Full-text search over product name, description and tags.
    Compiles user-supplied `q` directly as a regex — supports ReDoS and
    regex-injection (e.g. `(a+)+$` will cause exponential backtracking).
    """
    try:
        pattern = re.compile(q, re.IGNORECASE)   # no re.escape()
    except re.error as exc:
        raise HTTPException(status_code=400, detail=f"Invalid search pattern: {exc}")

    matched = []
    for p in products().values():
        if not p.get("is_active", True):
            continue
        haystack = f"{p['name']} {p['description']} {' '.join(p.get('tags', []))}"
        if pattern.search(haystack):
            matched.append(p)

    if category:
        matched = [p for p in matched if p["category"] == category.value]

    offset = (page - 1) * page_size
    return [_to_response(p) for p in matched[offset : offset + page_size]]


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str):
    prod = products().get(product_id)
    if not prod or not prod.get("is_active", True):
        raise HTTPException(status_code=404, detail="Product not found")
    return _to_response(prod)


@router.post("", response_model=ProductResponse, status_code=201)
async def create_product(
    data: ProductCreate,
    current_user: dict = Depends(require_vendor_or_admin),
):
    prod_id = f"prod_{uuid.uuid4().hex[:8]}"
    sku = data.sku or f"SKU-{prod_id.upper()}"

    new_prod = {
        "product_id": prod_id,
        "name": data.name,
        "description": data.description,
        "price": data.price,       # negative price accepted if caller sends one
        "category": data.category.value,
        "stock": data.stock,
        "sku": sku,
        "tags": data.tags or [],
        "vendor_id": current_user["user_id"],
        "rating": 0.0,
        "review_count": 0,
        "weight_kg": data.weight_kg,
        "is_active": True,
        "created_at": datetime.now(timezone.utc),
    }
    products()[prod_id] = new_prod
    logger.info("Product created: %s by %s", prod_id, current_user["username"])
    return _to_response(new_prod)


@router.patch("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    data: ProductUpdate,
    current_user: dict = Depends(require_vendor_or_admin),
):
    prod = products().get(product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    # Vendors may only update their own products; admins can update any
    if current_user["role"] == "vendor" and prod["vendor_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Cannot modify another vendor's product")

    for field, value in data.model_dump(exclude_none=True).items():
        prod[field] = value

    return _to_response(prod)


@router.delete("/{product_id}", status_code=204)
async def delete_product(
    product_id: str,
    current_user: dict = Depends(require_vendor_or_admin),
):
    prod = products().get(product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")

    if current_user["role"] == "vendor" and prod["vendor_id"] != current_user["user_id"]:
        raise HTTPException(status_code=403, detail="Cannot delete another vendor's product")

    prod["is_active"] = False
    logger.info("Product soft-deleted: %s by %s", product_id, current_user["username"])


@router.get("/{product_id}/stock")
async def get_stock(product_id: str, _: dict = Depends(get_current_user)):
    prod = products().get(product_id)
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"product_id": product_id, "stock": prod["stock"], "sku": prod["sku"]}
