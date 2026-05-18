"""
Seed Router
───────────
Development-only endpoints to populate and reset dummy data.
Useful for demos, interviews, and testing without a real database.
"""

from fastapi import APIRouter
from pydantic import BaseModel
from utils.seeder import seed_dummy_data
from utils.store import _store   # direct access to reset

router = APIRouter(prefix="/dev", tags=["Dev / Seed"])


class SeedResponse(BaseModel):
    message: str
    seeded: list[str]
    skipped: list[str]
    total_in_store: int
    candidates_summary: list[dict]


@router.post("/seed", response_model=SeedResponse)
def seed(force: bool = False):
    """
    Seed the in-memory store with 7 dummy candidates across all onboarding stages.

    - force=false (default): skip candidates that already exist
    - force=true: overwrite existing candidates with fresh dummy data

    Candidates seeded:
      CAND-001  Aarav Sharma     — DOCUMENT_COLLECTION (partial docs)
      CAND-002  Priya Menon      — OFFER_INITIATED (awaiting acceptance)
      CAND-003  Rohan Desai      — OFFER_ACCEPTED (Day 1 not started)
      CAND-004  Sneha Kulkarni   — DAY_ONE (HR done, training pending)
      CAND-005  Kiran Patil      — ACTIVE field role (WhatsApp pending)
      CAND-006  Divya Nair       — COMPLETED
      CAND-007  Arjun Mehta      — DOCUMENT_COLLECTION (just started, field)
    """
    result = seed_dummy_data(force=force)

    from utils.store import get
    summary = []
    for cid in result["seeded"] + result["skipped"]:
        s = get(cid)
        if s:
            summary.append({
                "candidate_id": s.candidate_id,
                "name":         s.personal_details.full_name if s.personal_details else "—",
                "role_type":    s.role_type,
                "stage":        s.stage.value,
            })

    return SeedResponse(
        message=f"Seeded {len(result['seeded'])} candidates. Skipped {len(result['skipped'])} (already exist). Use ?force=true to overwrite.",
        seeded=result["seeded"],
        skipped=result["skipped"],
        total_in_store=result["total_in_store"],
        candidates_summary=summary,
    )


@router.post("/reset")
def reset():
    """
    Wipe ALL candidates from the in-memory store and re-seed fresh dummy data.
    Use this to get back to a clean state during a demo.
    """
    _store.clear()
    result = seed_dummy_data(force=True)
    return {
        "message": "Store wiped and re-seeded with fresh dummy data.",
        "candidates": result["seeded"],
    }


@router.delete("/clear")
def clear():
    """Wipe the in-memory store completely (no re-seed)."""
    count = len(_store)
    _store.clear()
    return {"message": f"Cleared {count} candidates from the store."}