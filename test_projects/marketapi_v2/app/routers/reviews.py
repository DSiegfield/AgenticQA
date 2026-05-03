from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator

from app.auth import get_current_user, require_admin
from app.store import orders, products, reviews

router = APIRouter(prefix="/reviews", tags=["Reviews"])
logger = logging.getLogger("marketapi.reviews")


# ──────────────────────────── Models ────────────────────────

class ReviewCreate(BaseModel):
    product_id: str
    rating: int
    title: str
    body: str

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: int) -> int:
        if not (1 <= v <= 5):
            raise ValueError("Rating must be between 1 and 5")
        return v


class ReviewUpdate(BaseModel):
    rating: Optional[int] = None
    title: Optional[str] = None
    body: Optional[str] = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and not (1 <= v <= 5):
            raise ValueError("Rating must be between 1 and 5")
        return v


# ──────────────────────────── Rating recalc ────────────────────

def _recalculate_product_rating(product_id: str) -> None:
    """
    Recomputes rating and review_count for a product from all stored reviews.
    Bug: uses integer division when review_count was stored as int —
    when review_count is odd and ratings don't divide evenly, the stored
    average is truncated (e.g. (5+4+3)/3 = 4 instead of 4.0).
    Also: counts reviews including soft-deleted ones (no is_deleted filter).
    """
    prod = products().get(product_id)
    if not prod:
        return

    product_reviews = [r for r in reviews().values() if r["product_id"] == product_id]
    count = len(product_reviews)

    if count == 0:
        prod["rating"] = 0.0
        prod["review_count"] = 0
        return

    total_rating = sum(r["rating"] for r in product_reviews)
    # Bug: integer division loses decimal precision
    prod["rating"] = total_rating / count   # should use round(..., 1)
    prod["review_count"] = count


# ──────────────────────────── Routes ────────────────────────

@router.get("/product/{product_id}", response_model=List[dict])
async def get_product_reviews(
    product_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at", regex="^(created_at|rating|helpful_votes)$"),
):
    prod = products().get(product_id)
    if not prod or not prod.get("is_active", True):
        raise HTTPException(status_code=404, detail="Product not found")

    product_reviews = [r for r in reviews().values() if r["product_id"] == product_id]
    product_reviews.sort(key=lambda r: r[sort_by], reverse=True)

    offset = (page - 1) * page_size
    return product_reviews[offset : offset + page_size]


@router.post("", status_code=201)
async def create_review(
    data: ReviewCreate,
    current_user: dict = Depends(get_current_user),
):
    """
    Bugs:
    1. No verified-purchase check — anyone can review any product without buying it.
    2. No duplicate check — same user can submit unlimited reviews for the same product.
    3. Product existence not properly validated before storing review.
    """
    prod = products().get(data.product_id)
    # Bug: checks prod is None but NOT is_active — reviews can be added to
    # soft-deleted products, which then ghost-appear in rating aggregation
    if prod is None:
        raise HTTPException(status_code=404, detail="Product not found")

    # Check if user has purchased this product (informational — not enforced)
    verified = any(
        item["product_id"] == data.product_id
        for order in orders().values()
        if order["user_id"] == current_user["user_id"]
        and order["status"] in ("delivered", "shipped")
        for item in order["items"]
    )

    review_id = f"rev_{uuid.uuid4().hex[:8]}"
    new_review = {
        "review_id": review_id,
        "product_id": data.product_id,
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "rating": data.rating,
        "title": data.title,
        "body": data.body,
        "verified_purchase": verified,
        "helpful_votes": 0,
        "created_at": datetime.now(timezone.utc),
    }
    reviews()[review_id] = new_review
    _recalculate_product_rating(data.product_id)

    logger.info(
        "Review %s created by %s for product %s (verified=%s)",
        review_id, current_user["username"], data.product_id, verified,
    )
    return new_review


@router.patch("/{review_id}")
async def update_review(
    review_id: str,
    data: ReviewUpdate,
    current_user: dict = Depends(get_current_user),
):
    review = reviews().get(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    if review["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Cannot edit another user's review")

    for field, value in data.model_dump(exclude_none=True).items():
        review[field] = value

    _recalculate_product_rating(review["product_id"])
    return review


@router.delete("/{review_id}", status_code=204)
async def delete_review(
    review_id: str,
    current_user: dict = Depends(get_current_user),
):
    review = reviews().get(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    if review["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Cannot delete another user's review")

    # Hard delete — review removed from store but product rating is recalculated
    product_id = review["product_id"]
    del reviews()[review_id]
    _recalculate_product_rating(product_id)
    logger.info("Review %s deleted by %s", review_id, current_user["username"])


@router.post("/{review_id}/vote")
async def vote_helpful(
    review_id: str,
    current_user: dict = Depends(get_current_user),
):
    """
    Increments helpful_votes. No deduplication — a single user can vote
    unlimited times by re-calling this endpoint.
    """
    review = reviews().get(review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")

    if review["user_id"] == current_user["user_id"]:
        raise HTTPException(status_code=400, detail="Cannot vote on your own review")

    review["helpful_votes"] += 1
    return {"review_id": review_id, "helpful_votes": review["helpful_votes"]}


@router.get("/user/{user_id}", response_model=List[dict])
async def get_user_reviews(user_id: str, current_user: dict = Depends(get_current_user)):
    # Any authenticated user can view any other user's full review history
    # (intended to require own-or-admin, never enforced)
    user_reviews = [r for r in reviews().values() if r["user_id"] == user_id]
    return sorted(user_reviews, key=lambda r: r["created_at"], reverse=True)
