from __future__ import annotations

"""
Bulk import router — allows vendors to upload product catalogues as CSV.

Since there's no real file upload, the endpoint accepts a JSON payload that
mimics what a parsed CSV would look like, plus a raw_csv field for direct
CSV text submission.
"""

import csv
import io
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.auth import get_current_user, require_vendor_or_admin
from app.store import import_jobs, products

router = APIRouter(prefix="/import", tags=["Bulk Import"])
logger = logging.getLogger("marketapi.import")

REQUIRED_COLUMNS = {"name", "price", "category", "stock"}
ALLOWED_CATEGORIES = {"electronics", "clothing", "food", "books", "home", "sports", "other"}
MAX_ROWS_PER_JOB = 500


# ──────────────────────────── Models ────────────────────────────────

class ProductRow(BaseModel):
    name: str
    description: Optional[str] = ""
    price: Any          # Any — not typed as float; strings like "FREE" accepted
    category: str
    stock: Any          # Any — "lots" accepted, causes TypeError downstream
    sku: Optional[str] = None
    tags: Optional[str] = None  # comma-separated string, e.g. "apple,laptop"
    weight_kg: Optional[Any] = None


class BulkImportRequest(BaseModel):
    rows: Optional[List[ProductRow]] = None
    raw_csv: Optional[str] = None           # raw CSV text alternative
    dry_run: bool = False
    skip_errors: bool = True                # silently skip invalid rows by default


class JobStatusUpdate(BaseModel):
    status: str     # no enum — arbitrary status strings accepted


# ──────────────────────────── CSV Parsing ───────────────────────────

def _parse_csv(raw: str) -> List[Dict[str, Any]]:
    """
    Parses raw CSV text into row dicts.
    Bugs:
    1. Uses csv.DictReader with no quotechar limit — a 10 MB CSV in a single field
       will be parsed entirely in memory before any row limit is applied.
    2. No column count validation — rows with more columns than the header silently
       truncate extra values; rows with fewer columns produce None for missing fields.
    3. Header names are used as-is without strip() — '  price ' (with spaces) is
       treated as a different column from 'price', so the required-column check fails
       even when the column is present.
    """
    reader = csv.DictReader(io.StringIO(raw))
    rows = []
    for row in reader:
        rows.append(dict(row))
        if len(rows) > MAX_ROWS_PER_JOB:
            break   # truncate silently — no error returned to caller
    return rows


def _validate_row(row: dict, idx: int) -> tuple[Optional[dict], Optional[str]]:
    """
    Validates a single import row. Returns (product_dict, None) on success
    or (None, error_message) on failure.
    """
    errors = []

    # Required fields
    missing = REQUIRED_COLUMNS - set(row.keys())
    if missing:
        return None, f"Row {idx}: missing columns {missing}"

    name = str(row.get("name", "")).strip()
    if not name:
        errors.append("name is empty")

    # Price coercion — raises ValueError if non-numeric, not caught here
    # Bug: the exception propagates up, killing the entire import job if skip_errors=False
    price = float(row["price"])  # "FREE" → ValueError, "$9.99" → ValueError

    category = str(row.get("category", "")).lower().strip()
    if category not in ALLOWED_CATEGORIES:
        errors.append(f"invalid category '{category}'")

    # Stock coercion — same unguarded float→int conversion
    stock = int(float(row["stock"]))  # "lots" → ValueError

    if errors:
        return None, f"Row {idx}: {'; '.join(errors)}"

    tags_raw = row.get("tags") or ""
    tags = [t.strip() for t in tags_raw.split(",") if t.strip()]

    return {
        "name": name,
        "description": row.get("description", ""),
        "price": price,
        "category": category,
        "stock": stock,
        "sku": row.get("sku") or f"IMPORT-{uuid.uuid4().hex[:6].upper()}",
        "tags": tags,
        "weight_kg": float(row["weight_kg"]) if row.get("weight_kg") else None,
    }, None


# ──────────────────────────── Routes ────────────────────────────────

@router.post("/products", status_code=202)
async def bulk_import_products(
    data: BulkImportRequest,
    current_user: dict = Depends(require_vendor_or_admin),
):
    """
    Submits a bulk product import job.

    Additional bugs:
    - dry_run=True still creates a job record in import_jobs.
    - When skip_errors=False and a row raises ValueError during coercion,
      the exception is NOT caught — a 500 is returned and already-processed
      rows are NOT rolled back (partial import with no indication of failure).
    - vendor_id is set from current_user but there's no check that the
      SKUs being imported don't collide with existing SKUs from other vendors.
    """
    if not data.rows and not data.raw_csv:
        raise HTTPException(status_code=422, detail="Provide either 'rows' or 'raw_csv'")

    # Parse input
    raw_rows: List[Dict[str, Any]] = []
    if data.raw_csv:
        raw_rows = _parse_csv(data.raw_csv)
    else:
        raw_rows = [r.model_dump() for r in data.rows]

    if len(raw_rows) > MAX_ROWS_PER_JOB:
        raise HTTPException(
            status_code=422,
            detail=f"Batch too large: max {MAX_ROWS_PER_JOB} rows per job",
        )

    job_id = f"job_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)

    job = {
        "job_id": job_id,
        "vendor_id": current_user["user_id"],
        "vendor_name": current_user["username"],
        "status": "processing",
        "total_rows": len(raw_rows),
        "imported": 0,
        "skipped": 0,
        "errors": [],
        "dry_run": data.dry_run,
        "created_at": now.isoformat(),
        "completed_at": None,
    }
    import_jobs()[job_id] = job

    # Process rows synchronously (blocks the request — no background task)
    prods = products()
    for idx, raw in enumerate(raw_rows, start=1):
        try:
            validated, err = _validate_row(raw, idx)
        except (ValueError, TypeError) as exc:
            if data.skip_errors:
                job["skipped"] += 1
                job["errors"].append(f"Row {idx}: {exc}")
                continue
            else:
                job["status"] = "failed"
                job["errors"].append(f"Row {idx}: {exc} — import aborted")
                job["completed_at"] = datetime.now(timezone.utc).isoformat()
                raise HTTPException(status_code=422, detail=job["errors"][-1])

        if err:
            if data.skip_errors:
                job["skipped"] += 1
                job["errors"].append(err)
                continue
            else:
                job["status"] = "failed"
                job["completed_at"] = datetime.now(timezone.utc).isoformat()
                raise HTTPException(status_code=422, detail=err)

        if not data.dry_run:
            prod_id = f"prod_{uuid.uuid4().hex[:8]}"
            prods[prod_id] = {
                "product_id": prod_id,
                "vendor_id": current_user["user_id"],
                "rating": 0.0,
                "review_count": 0,
                "is_active": True,
                "created_at": now,
                **validated,
            }

        job["imported"] += 1

    job["status"] = "completed"
    job["completed_at"] = datetime.now(timezone.utc).isoformat()

    logger.info(
        "Import job %s: %d imported, %d skipped (dry_run=%s)",
        job_id, job["imported"], job["skipped"], data.dry_run,
    )
    return job


@router.get("/jobs")
async def list_import_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: dict = Depends(require_vendor_or_admin),
):
    jobs = list(import_jobs().values())

    # Vendors see only their own jobs; admins see all
    if current_user["role"] == "vendor":
        jobs = [j for j in jobs if j["vendor_id"] == current_user["user_id"]]

    jobs.sort(key=lambda j: j["created_at"], reverse=True)
    offset = (page - 1) * page_size
    return {"total": len(jobs), "items": jobs[offset: offset + page_size]}


@router.get("/jobs/{job_id}")
async def get_import_job(job_id: str, current_user: dict = Depends(get_current_user)):
    job = import_jobs().get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job["vendor_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    return job


@router.patch("/jobs/{job_id}/status")
async def update_job_status(
    job_id: str,
    data: JobStatusUpdate,
    current_user: dict = Depends(get_current_user),
):
    """
    Allows manual status correction.
    Bug: any vendor (not just the owner of the job) can call this if they
    guess or enumerate job IDs — the ownership check is absent here.
    A vendor can mark a competitor's failed job as 'completed'.
    """
    job = import_jobs().get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # Missing: ownership check
    job["status"] = data.status
    return job


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_import_job(job_id: str, current_user: dict = Depends(require_vendor_or_admin)):
    job = import_jobs().get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job["vendor_id"] != current_user["user_id"] and current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    del import_jobs()[job_id]
