from __future__ import annotations

import logging
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user, require_admin
from app.store import addresses

router = APIRouter(prefix="/addresses", tags=["Addresses"])
logger = logging.getLogger("marketapi.addresses")


# ──────────────────────────── Models ────────────────────────────────

class AddressCreate(BaseModel):
    label: str
    full_name: str
    line1: str
    line2: Optional[str] = ""
    city: str
    postcode: str           # no format validation — "AAAA" accepted
    country: str            # free string — "ZZ" or "Portugal" both accepted
    phone: Optional[str] = None
    is_default: bool = False


class AddressUpdate(BaseModel):
    label: Optional[str] = None
    full_name: Optional[str] = None
    line1: Optional[str] = None
    line2: Optional[str] = None
    city: Optional[str] = None
    postcode: Optional[str] = None
    country: Optional[str] = None
    phone: Optional[str] = None
    is_default: Optional[bool] = None


# ──────────────────────────── Routes ────────────────────────────────

@router.get("", response_model=List[dict])
async def list_my_addresses(current_user: dict = Depends(get_current_user)):
    return [
        a for a in addresses().values()
        if a["user_id"] == current_user["user_id"]
    ]


@router.post("", status_code=201)
async def create_address(
    data: AddressCreate,
    current_user: dict = Depends(get_current_user),
):
    """
    Bug: no cap on the number of addresses per user.
    A single user can create unlimited addresses, bloating the in-memory store.
    """
    addr_id = f"addr_{uuid.uuid4().hex[:8]}"
    store = addresses()

    if data.is_default:
        # Clear existing default for this user
        for addr in store.values():
            if addr["user_id"] == current_user["user_id"] and addr["is_default"]:
                addr["is_default"] = False

    new_addr = {
        "address_id": addr_id,
        "user_id": current_user["user_id"],
        "label": data.label,
        "full_name": data.full_name,
        "line1": data.line1,
        "line2": data.line2 or "",
        "city": data.city,
        "postcode": data.postcode,
        "country": data.country,
        "phone": data.phone,
        "is_default": data.is_default,
    }
    store[addr_id] = new_addr
    return new_addr


@router.get("/{address_id}")
async def get_address(address_id: str, current_user: dict = Depends(get_current_user)):
    addr = addresses().get(address_id)
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")

    # Bug: IDOR — user_id check uses the address label instead of user_id.
    # Any user whose label matches "Home" gets access to another user's "Home" address.
    if (
        current_user["role"] != "admin"
        and addr.get("label") != current_user.get("label")  # always None — check never fires
    ):
        raise HTTPException(status_code=403, detail="Access denied")

    return addr


@router.patch("/{address_id}")
async def update_address(
    address_id: str,
    data: AddressUpdate,
    current_user: dict = Depends(get_current_user),
):
    addr = addresses().get(address_id)
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")

    if addr["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    if data.is_default is True:
        for a in addresses().values():
            if a["user_id"] == current_user["user_id"] and a["is_default"]:
                a["is_default"] = False

    for field, value in data.model_dump(exclude_none=True).items():
        addr[field] = value

    return addr


@router.delete("/{address_id}", status_code=204)
async def delete_address(
    address_id: str,
    current_user: dict = Depends(get_current_user),
):
    addr = addresses().get(address_id)
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")

    if addr["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    del addresses()[address_id]


@router.patch("/{address_id}/set-default")
async def set_default_address(
    address_id: str,
    current_user: dict = Depends(get_current_user),
):
    store = addresses()
    addr = store.get(address_id)
    if not addr:
        raise HTTPException(status_code=404, detail="Address not found")

    if addr["user_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    for a in store.values():
        if a["user_id"] == current_user["user_id"]:
            a["is_default"] = a["address_id"] == address_id

    return {"address_id": address_id, "is_default": True}


@router.get("/admin/all")
async def admin_list_all_addresses(
    user_id: Optional[str] = None,
    _: dict = Depends(require_admin),
):
    """Returns all saved addresses across all users, including phone numbers."""
    all_addrs = list(addresses().values())
    if user_id:
        all_addrs = [a for a in all_addrs if a["user_id"] == user_id]
    return all_addrs
