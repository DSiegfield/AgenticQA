"""
MiniAPI — backend minimalista para testes.
Um único ficheiro, sem dependências pesadas.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

# ── Config ──────────────────────────────────────────────────
SECRET = "miniapi-dev-secret"
ALGO   = "HS256"

app  = FastAPI(title="MiniAPI", version="1.0.0")
pwd  = CryptContext(schemes=["bcrypt"], deprecated="auto")
auth = HTTPBearer()

# ── Mock data ───────────────────────────────────────────────
USERS: dict = {
    "usr_1": {"id": "usr_1", "username": "admin",  "password": pwd.hash("admin123"),  "role": "admin"},
    "usr_2": {"id": "usr_2", "username": "alice",  "password": pwd.hash("alice123"),  "role": "user"},
}

ITEMS: dict = {
    "item_1": {"id": "item_1", "name": "Widget A", "price": 9.99,  "stock": 100, "owner": "usr_2"},
    "item_2": {"id": "item_2", "name": "Widget B", "price": 24.99, "stock": 5,   "owner": "usr_2"},
}

ORDERS: dict = {}

# ── Models ──────────────────────────────────────────────────
class LoginIn(BaseModel):
    username: str
    password: str

class ItemIn(BaseModel):
    name: str
    price: float
    stock: int

class OrderIn(BaseModel):
    item_id: str
    quantity: int

# ── Auth helpers ────────────────────────────────────────────
def make_token(user_id: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    return jwt.encode({"sub": user_id, "exp": exp}, SECRET, algorithm=ALGO)

def current_user(creds: HTTPAuthorizationCredentials = Depends(auth)) -> dict:
    try:
        payload = jwt.decode(creds.credentials, SECRET, algorithms=[ALGO])
    except JWTError:
        raise HTTPException(401, "Invalid token")
    user = USERS.get(payload["sub"])
    if not user:
        raise HTTPException(401, "User not found")
    return user

def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user

# ── Auth ────────────────────────────────────────────────────
@app.post("/login")
def login(data: LoginIn):
    user = next((u for u in USERS.values() if u["username"] == data.username), None)
    if not user or not pwd.verify(data.password, user["password"]):
        raise HTTPException(401, "Bad credentials")
    return {"token": make_token(user["id"]), "role": user["role"]}

# ── Items ───────────────────────────────────────────────────
@app.get("/items")
def list_items():
    return list(ITEMS.values())

@app.get("/items/{item_id}")
def get_item(item_id: str):
    item = ITEMS.get(item_id)
    if not item:
        raise HTTPException(404, "Not found")
    return item

@app.post("/items", status_code=201)
def create_item(data: ItemIn, user: dict = Depends(current_user)):
    iid = f"item_{uuid.uuid4().hex[:6]}"
    ITEMS[iid] = {"id": iid, "owner": user["id"], **data.model_dump()}
    return ITEMS[iid]

@app.patch("/items/{item_id}")
def update_item(item_id: str, data: ItemIn, user: dict = Depends(current_user)):
    item = ITEMS.get(item_id)
    if not item:
        raise HTTPException(404, "Not found")
    if item["owner"] != user["id"] and user["role"] != "admin":
        raise HTTPException(403, "Forbidden")
    item.update(data.model_dump())
    return item

@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: str, user: dict = Depends(require_admin)):
    if item_id not in ITEMS:
        raise HTTPException(404, "Not found")
    del ITEMS[item_id]

# ── Orders ──────────────────────────────────────────────────
@app.post("/orders", status_code=201)
def create_order(data: OrderIn, user: dict = Depends(current_user)):
    item = ITEMS.get(data.item_id)
    if not item:
        raise HTTPException(404, "Item not found")
    if item["stock"] < data.quantity:
        raise HTTPException(409, f"Only {item['stock']} in stock")
    item["stock"] -= data.quantity
    oid = f"ord_{uuid.uuid4().hex[:6]}"
    ORDERS[oid] = {
        "id": oid, "user": user["username"], "item": item["name"],
        "quantity": data.quantity, "total": round(item["price"] * data.quantity, 2),
        "status": "confirmed", "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return ORDERS[oid]

@app.get("/orders")
def list_orders(user: dict = Depends(current_user)):
    if user["role"] == "admin":
        return list(ORDERS.values())
    return [o for o in ORDERS.values() if o["user"] == user["username"]]

# ── Admin ───────────────────────────────────────────────────
@app.get("/admin/users")
def list_users(_: dict = Depends(require_admin)):
    return [{"id": u["id"], "username": u["username"], "role": u["role"]} for u in USERS.values()]

@app.get("/health")
def health():
    return {"status": "ok"}
