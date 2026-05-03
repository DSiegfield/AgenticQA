# MarketAPI

Multi-vendor e-commerce REST backend built with **FastAPI** and **Python 3.12**.
No database — all state is held in-memory, making it trivially portable for testing.

## Quick start

```bash
# Docker
docker build -t marketapi .
docker run -p 8000:8000 marketapi

# Local
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Swagger UI → http://localhost:8000/docs

## Seed credentials

| Username | Password | Role |
|---|---|---|
| admin | Admin@2024! | admin |
| techstore_pt | Vendor#Pass99 | vendor |
| joao_silva | JoaoPass123 | customer |
| maria_costa | Maria@Secure1 | customer |

## Discount codes

| Code | Type | Min order |
|---|---|---|
| SAVE10 | 10% off | €50 |
| TECH50 | €50 off | €200 |
| NEWUSER | 15% off | — |
| MEGADEAL | 10% + €30 off | €100 |

## Routers

- /api/v1/auth       — register, login, refresh, password reset
- /api/v1/products   — CRUD, search, stock
- /api/v1/orders     — place, list, cancel, status
- /api/v1/cart       — add/remove items, preview, discounts
- /api/v1/reviews    — submit, vote, aggregate ratings
- /api/v1/users      — profile, admin controls
- /api/v1/reports    — revenue, top products, timeline, inventory
- /api/v1/admin      — bulk ops, export, impersonate, audit log
