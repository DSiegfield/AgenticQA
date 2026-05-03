from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, field_validator


# ──────────────────────────── Enums ────────────────────────────

class UserRole(str, Enum):
    CUSTOMER = "customer"
    VENDOR = "vendor"
    ADMIN = "admin"


class OrderStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class ProductCategory(str, Enum):
    ELECTRONICS = "electronics"
    CLOTHING = "clothing"
    FOOD = "food"
    BOOKS = "books"
    HOME = "home"
    SPORTS = "sports"
    OTHER = "other"


# ──────────────────────────── Auth ────────────────────────────

class UserRegister(BaseModel):
    username: str
    email: str          # plain str — no EmailStr; malformed emails accepted
    password: str
    full_name: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        if len(v) < 3:
            raise ValueError("Username must be at least 3 characters")
        return v.lower().strip()


class UserLogin(BaseModel):
    username: str
    password: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ──────────────────────────── Products ────────────────────────

class ProductCreate(BaseModel):
    name: str
    description: str
    price: float            # no ge=0 — negative prices are silently accepted
    category: ProductCategory
    stock: int              # no ge=0 — negative stock accepted
    sku: Optional[str] = None
    tags: Optional[List[str]] = []
    weight_kg: Optional[float] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    stock: Optional[int] = None
    tags: Optional[List[str]] = None
    weight_kg: Optional[float] = None


class ProductSearchParams(BaseModel):
    query: Optional[str] = None
    category: Optional[ProductCategory] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    in_stock: Optional[bool] = None
    page: int = 1
    page_size: int = 20


# ──────────────────────────── Orders ────────────────────────

class OrderItem(BaseModel):
    product_id: str
    quantity: int           # no ge=1 — zero or negative quantities are valid


class OrderCreate(BaseModel):
    items: List[OrderItem]
    shipping_address: str
    discount_code: Optional[str] = None
    webhook_url: Optional[str] = None   # SSRF vector — no URL allow-list


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    note: Optional[str] = None


# ──────────────────────────── Users ────────────────────────

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    webhook_url: Optional[str] = None


# ──────────────────────────── Responses ────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    user_id: str
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class ProductResponse(BaseModel):
    product_id: str
    name: str
    description: str
    price: float
    category: str
    stock: int
    sku: str
    tags: List[str]
    vendor_id: str
    rating: float
    review_count: int
    created_at: datetime


class OrderResponse(BaseModel):
    order_id: str
    user_id: str
    items: list
    subtotal: float
    discount_amount: float
    total_amount: float
    status: str
    shipping_address: str
    created_at: datetime
    updated_at: datetime
