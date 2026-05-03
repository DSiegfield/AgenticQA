"""
In-memory data store — simulates a production database.
All collections are plain dicts keyed by their primary ID.
"""
from __future__ import annotations

from datetime import datetime, timezone
from passlib.context import CryptContext

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ──────────────────────────── Users ────────────────────────────
_users: dict[str, dict] = {
    "usr_001": {
        "user_id": "usr_001",
        "username": "admin",
        "email": "admin@marketapi.io",
        "hashed_password": _pwd.hash("Admin@2024!"),
        "full_name": "System Administrator",
        "role": "admin",
        "is_active": True,
        "phone": "+351912000001",
        "webhook_url": None,
        "failed_logins": 0,
        "last_login": None,
        "created_at": datetime(2023, 1, 10, tzinfo=timezone.utc),
    },
    "usr_002": {
        "user_id": "usr_002",
        "username": "techstore_pt",
        "email": "ops@techstore.pt",
        "hashed_password": _pwd.hash("Vendor#Pass99"),
        "full_name": "TechStore Portugal",
        "role": "vendor",
        "is_active": True,
        "phone": "+351961000002",
        "webhook_url": "https://techstore.pt/hooks/orders",
        "failed_logins": 0,
        "last_login": None,
        "created_at": datetime(2023, 3, 15, tzinfo=timezone.utc),
    },
    "usr_003": {
        "user_id": "usr_003",
        "username": "joao_silva",
        "email": "joao.silva@gmail.com",
        "hashed_password": _pwd.hash("JoaoPass123"),
        "full_name": "João Silva",
        "role": "customer",
        "is_active": True,
        "phone": "+351935000003",
        "webhook_url": None,
        "failed_logins": 0,
        "last_login": None,
        "created_at": datetime(2023, 6, 22, tzinfo=timezone.utc),
    },
    "usr_004": {
        "user_id": "usr_004",
        "username": "maria_costa",
        "email": "maria.costa@outlook.pt",
        "hashed_password": _pwd.hash("Maria@Secure1"),
        "full_name": "Maria Costa",
        "role": "customer",
        "is_active": True,
        "phone": "+351912000004",
        "webhook_url": None,
        "failed_logins": 0,
        "last_login": None,
        "created_at": datetime(2023, 9, 5, tzinfo=timezone.utc),
    },
}

# ──────────────────────────── Products ────────────────────────
_products: dict[str, dict] = {
    "prod_001": {
        "product_id": "prod_001",
        "name": 'MacBook Pro 16" M3 Pro',
        "description": "Apple MacBook Pro with M3 Pro chip, 18 GB RAM, 512 GB SSD. Perfect for developers.",
        "price": 2499.99,
        "category": "electronics",
        "stock": 12,
        "sku": "APP-MBP16-M3P-512",
        "tags": ["apple", "laptop", "m3", "professional"],
        "vendor_id": "usr_002",
        "rating": 4.8,
        "review_count": 134,
        "weight_kg": 2.15,
        "is_active": True,
        "created_at": datetime(2023, 11, 7, tzinfo=timezone.utc),
    },
    "prod_002": {
        "product_id": "prod_002",
        "name": "Sony WH-1000XM5",
        "description": "Industry-leading noise-cancelling wireless headphones with 30-hour battery life.",
        "price": 349.99,
        "category": "electronics",
        "stock": 45,
        "sku": "SNY-WH1000XM5-BLK",
        "tags": ["sony", "headphones", "noise-cancelling", "wireless"],
        "vendor_id": "usr_002",
        "rating": 4.7,
        "review_count": 912,
        "weight_kg": 0.25,
        "is_active": True,
        "created_at": datetime(2023, 8, 20, tzinfo=timezone.utc),
    },
    "prod_003": {
        "product_id": "prod_003",
        "name": "Ergonomic Office Chair Pro",
        "description": "Premium mesh ergonomic chair with lumbar support, 4D armrests, and tilt mechanism.",
        "price": 599.00,
        "category": "home",
        "stock": 7,
        "sku": "HME-CHAIR-ERG-PRO",
        "tags": ["office", "ergonomic", "chair", "furniture"],
        "vendor_id": "usr_002",
        "rating": 4.5,
        "review_count": 278,
        "weight_kg": 18.5,
        "is_active": True,
        "created_at": datetime(2023, 7, 14, tzinfo=timezone.utc),
    },
    "prod_004": {
        "product_id": "prod_004",
        "name": "Clean Code — Robert C. Martin",
        "description": "A Handbook of Agile Software Craftsmanship. Essential reading for every developer.",
        "price": 34.99,
        "category": "books",
        "stock": 200,
        "sku": "BKS-CLEANCODE-001",
        "tags": ["programming", "clean-code", "software-engineering"],
        "vendor_id": "usr_002",
        "rating": 4.9,
        "review_count": 1893,
        "weight_kg": 0.45,
        "is_active": True,
        "created_at": datetime(2023, 5, 3, tzinfo=timezone.utc),
    },
    "prod_005": {
        "product_id": "prod_005",
        "name": "Logitech MX Master 3S",
        "description": "Advanced wireless mouse with 8K DPI, MagSpeed scroll wheel, and multi-device support.",
        "price": 109.99,
        "category": "electronics",
        "stock": 88,
        "sku": "LGT-MXMASTER3S-GRY",
        "tags": ["logitech", "mouse", "wireless", "productivity"],
        "vendor_id": "usr_002",
        "rating": 4.6,
        "review_count": 2341,
        "weight_kg": 0.14,
        "is_active": True,
        "created_at": datetime(2024, 1, 8, tzinfo=timezone.utc),
    },
}

# ──────────────────────────── Orders ────────────────────────
_orders: dict[str, dict] = {
    "ord_001": {
        "order_id": "ord_001",
        "user_id": "usr_003",
        "customer_name": "João Silva",
        "items": [{"product_id": "prod_002", "quantity": 1, "unit_price": 349.99}],
        "subtotal": 349.99,
        "discount_amount": 0.0,
        "total_amount": 349.99,
        "status": "delivered",
        "shipping_address": "Rua Augusta 123, 1100-048 Lisboa",
        "discount_code": None,
        "webhook_url": None,
        "created_at": datetime(2024, 1, 12, tzinfo=timezone.utc),
        "updated_at": datetime(2024, 1, 18, tzinfo=timezone.utc),
    },
    "ord_002": {
        "order_id": "ord_002",
        "user_id": "usr_004",
        "customer_name": "Maria Costa",
        "items": [
            {"product_id": "prod_004", "quantity": 2, "unit_price": 34.99},
            {"product_id": "prod_005", "quantity": 1, "unit_price": 109.99},
        ],
        "subtotal": 179.97,
        "discount_amount": 17.997,
        "total_amount": 161.973,
        "status": "shipped",
        "shipping_address": "Av. da Liberdade 200, 1250-147 Lisboa",
        "discount_code": "SAVE10",
        "webhook_url": None,
        "created_at": datetime(2024, 2, 5, tzinfo=timezone.utc),
        "updated_at": datetime(2024, 2, 7, tzinfo=timezone.utc),
    },
}

# ──────────────────────────── Discount Codes ────────────────────
_discount_codes: dict[str, dict] = {
    "SAVE10": {
        "type": "percentage",
        "value": 10.0,
        "min_order": 50.0,
        "uses_left": 500,
        "description": "10% off orders over €50",
    },
    "TECH50": {
        "type": "fixed",
        "value": 50.0,
        "min_order": 200.0,
        "uses_left": 20,
        "description": "€50 off orders over €200",
    },
    "NEWUSER": {
        "type": "percentage",
        "value": 15.0,
        "min_order": 0.0,
        "uses_left": 999,
        "description": "15% welcome discount",
    },
    "MEGADEAL": {
        "type": "combo",
        "percentage": 10.0,
        "fixed": 30.0,
        "min_order": 100.0,
        "uses_left": 50,
        "description": "10% + €30 off orders over €100",
    },
}

# ──────────────────────────── Password Reset Tokens ────────────────────
_reset_tokens: dict[str, dict] = {}

# ──────────────────────────── Refresh Token Sessions ────────────────────
_sessions: dict[str, str] = {}  # token -> user_id


# ──────────────────────────── Accessors ────────────────────────────

def users() -> dict[str, dict]:
    return _users

def products() -> dict[str, dict]:
    return _products

def orders() -> dict[str, dict]:
    return _orders

def discount_codes() -> dict[str, dict]:
    return _discount_codes

def reset_tokens() -> dict[str, dict]:
    return _reset_tokens

def sessions() -> dict[str, str]:
    return _sessions

# ──────────────────────────── Carts ────────────────────────────────────
_carts: dict = {
    "usr_003": {
        "cart_id": "usr_003",
        "user_id": "usr_003",
        "items": [{"product_id": "prod_001", "quantity": 1}],
        "applied_discount": None,
        "created_at": datetime(2024, 3, 1, tzinfo=timezone.utc),
        "updated_at": datetime(2024, 3, 1, tzinfo=timezone.utc),
    }
}

# ──────────────────────────── Reviews ────────────────────────────────────
_reviews: dict = {
    "rev_001": {
        "review_id": "rev_001",
        "product_id": "prod_002",
        "user_id": "usr_003",
        "username": "joao_silva",
        "rating": 5,
        "title": "Excellent headphones",
        "body": "Best noise cancelling I have ever used. Battery life is fantastic.",
        "verified_purchase": True,
        "helpful_votes": 12,
        "created_at": datetime(2024, 1, 20, tzinfo=timezone.utc),
    },
    "rev_002": {
        "review_id": "rev_002",
        "product_id": "prod_004",
        "user_id": "usr_004",
        "username": "maria_costa",
        "rating": 5,
        "title": "Must-read for every developer",
        "body": "Changed how I think about writing code. Highly recommended.",
        "verified_purchase": False,
        "helpful_votes": 7,
        "created_at": datetime(2024, 2, 14, tzinfo=timezone.utc),
    },
}

# ──────────────────────────── Audit Log ────────────────────────────────
_audit_log: list = []


def carts() -> dict:
    return _carts

def reviews() -> dict:
    return _reviews

def audit_log() -> list:
    return _audit_log

# ──────────────────────────── Shipping ────────────────────────────────
_shipments: dict = {
    "ship_001": {
        "shipment_id": "ship_001",
        "order_id": "ord_001",
        "carrier": "CTT",
        "tracking_number": "CT123456789PT",
        "status": "delivered",
        "origin": "Lisboa, PT",
        "destination": "Rua Augusta 123, 1100-048 Lisboa",
        "weight_kg": 0.25,
        "events": [
            {"timestamp": "2024-01-13T08:00:00Z", "location": "Lisboa Hub", "description": "Package accepted"},
            {"timestamp": "2024-01-14T09:30:00Z", "location": "Lisboa Sul", "description": "Out for delivery"},
            {"timestamp": "2024-01-14T14:45:00Z", "location": "Lisboa", "description": "Delivered"},
        ],
        "estimated_delivery": "2024-01-15",
        "label_url": "https://ctt.pt/labels/ship_001.pdf",
        "created_at": "2024-01-13T07:00:00Z",
    },
    "ship_002": {
        "shipment_id": "ship_002",
        "order_id": "ord_002",
        "carrier": "DHL",
        "tracking_number": "1234567890",
        "status": "in_transit",
        "origin": "Lisboa, PT",
        "destination": "Av. da Liberdade 200, 1250-147 Lisboa",
        "weight_kg": 1.04,
        "events": [
            {"timestamp": "2024-02-07T10:00:00Z", "location": "Lisboa DHL", "description": "Picked up"},
            {"timestamp": "2024-02-08T06:00:00Z", "location": "Lisboa Sort Center", "description": "In transit"},
        ],
        "estimated_delivery": "2024-02-09",
        "label_url": None,
        "created_at": "2024-02-07T09:00:00Z",
    },
}

# ──────────────────────────── Notifications ────────────────────────────
_notifications: dict = {
    "notif_001": {
        "notification_id": "notif_001",
        "user_id": "usr_003",
        "type": "order_shipped",
        "title": "Your order has shipped!",
        "body": "Order ord_001 is on its way. Tracking: CT123456789PT",
        "is_read": True,
        "metadata": {"order_id": "ord_001", "tracking": "CT123456789PT"},
        "created_at": "2024-01-13T08:05:00Z",
    },
    "notif_002": {
        "notification_id": "notif_002",
        "user_id": "usr_003",
        "type": "order_delivered",
        "title": "Order delivered!",
        "body": "Order ord_001 has been delivered.",
        "is_read": False,
        "metadata": {"order_id": "ord_001"},
        "created_at": "2024-01-14T15:00:00Z",
    },
    "notif_003": {
        "notification_id": "notif_003",
        "user_id": "usr_004",
        "type": "promo",
        "title": "Flash Sale — 20% off Electronics!",
        "body": "Use code FLASH20 at checkout. Valid for 24 hours.",
        "is_read": False,
        "metadata": {"discount_code": "FLASH20"},
        "created_at": "2024-02-10T09:00:00Z",
    },
}

# ──────────────────────────── Webhook Subscriptions ──────────────────
_webhook_subscriptions: dict = {
    "whs_001": {
        "subscription_id": "whs_001",
        "user_id": "usr_002",
        "url": "https://techstore.pt/hooks/orders",
        "events": ["order.created", "order.status_changed", "order.cancelled"],
        "secret": "whsec_techstore2024",
        "is_active": True,
        "failure_count": 0,
        "last_triggered": None,
        "created_at": "2023-04-01T12:00:00Z",
    },
}

# ──────────────────────────── Webhook Retry Queue ──────────────────
_webhook_queue: list = []


def shipments() -> dict:
    return _shipments

def notifications() -> dict:
    return _notifications

def webhook_subscriptions() -> dict:
    return _webhook_subscriptions

def webhook_queue() -> list:
    return _webhook_queue

# ──────────────────────────── Analytics Events ────────────────────────
_events: list = [
    {"event_id": "evt_001", "user_id": "usr_003", "session_id": "sess_aabbcc",
     "type": "product_view", "payload": {"product_id": "prod_001"}, "ip": "192.168.1.10",
     "user_agent": "Mozilla/5.0", "ts": "2024-03-01T10:00:00Z"},
    {"event_id": "evt_002", "user_id": "usr_003", "session_id": "sess_aabbcc",
     "type": "add_to_cart", "payload": {"product_id": "prod_001", "quantity": 1}, "ip": "192.168.1.10",
     "user_agent": "Mozilla/5.0", "ts": "2024-03-01T10:02:00Z"},
    {"event_id": "evt_003", "user_id": "usr_004", "session_id": "sess_ddeeff",
     "type": "product_view", "payload": {"product_id": "prod_002"}, "ip": "10.0.0.5",
     "user_agent": "Safari/17.0", "ts": "2024-03-01T11:00:00Z"},
    {"event_id": "evt_004", "user_id": None, "session_id": "sess_gghhii",
     "type": "product_view", "payload": {"product_id": "prod_005"}, "ip": "203.0.113.42",
     "user_agent": "Googlebot/2.1", "ts": "2024-03-02T09:00:00Z"},
]

# ──────────────────────────── Promotions & Flash Sales ────────────────
_promotions: dict = {
    "promo_001": {
        "promotion_id": "promo_001",
        "name": "Spring Electronics Sale",
        "type": "category_discount",
        "category": "electronics",
        "discount_pct": 15.0,
        "start_at": "2024-03-15T00:00:00Z",
        "end_at": "2024-03-22T23:59:59Z",
        "is_active": True,
        "max_uses": 1000,
        "uses": 234,
        "created_by": "usr_001",
        "stackable": False,
    },
    "promo_002": {
        "promotion_id": "promo_002",
        "name": "Buy 2 Books Get 1 Free",
        "type": "bogo",
        "category": "books",
        "buy_qty": 2,
        "free_qty": 1,
        "start_at": "2024-02-01T00:00:00Z",
        "end_at": "2024-12-31T23:59:59Z",
        "is_active": True,
        "max_uses": 500,
        "uses": 89,
        "created_by": "usr_001",
        "stackable": True,
    },
    "promo_003": {
        "promotion_id": "promo_003",
        "name": "Flash Sale — Logitech 20% off",
        "type": "product_discount",
        "product_ids": ["prod_005"],
        "discount_pct": 20.0,
        "start_at": "2024-03-20T14:00:00Z",
        "end_at": "2024-03-20T18:00:00Z",
        "is_active": False,
        "max_uses": 50,
        "uses": 50,
        "created_by": "usr_001",
        "stackable": False,
    },
}

# ──────────────────────────── Saved Addresses ────────────────────────
_addresses: dict = {
    "addr_001": {
        "address_id": "addr_001",
        "user_id": "usr_003",
        "label": "Home",
        "full_name": "João Silva",
        "line1": "Rua Augusta 123",
        "line2": "3º Dto",
        "city": "Lisboa",
        "postcode": "1100-048",
        "country": "PT",
        "phone": "+351935000003",
        "is_default": True,
    },
    "addr_002": {
        "address_id": "addr_002",
        "user_id": "usr_004",
        "label": "Work",
        "full_name": "Maria Costa",
        "line1": "Av. da Liberdade 200",
        "line2": "",
        "city": "Lisboa",
        "postcode": "1250-147",
        "country": "PT",
        "phone": "+351912000004",
        "is_default": True,
    },
}

# ──────────────────────────── Bulk Import Jobs ────────────────────────
_import_jobs: dict = {}


def events() -> list:
    return _events

def promotions() -> dict:
    return _promotions

def addresses() -> dict:
    return _addresses

def import_jobs() -> dict:
    return _import_jobs
