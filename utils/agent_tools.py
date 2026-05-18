"""
Agent Tools
───────────
Wraps onboarding graph actions as LangChain tools so the Groq agent
can call them based on conversational intent.

Each tool reads/writes state via the in-memory store and re-invokes
the LangGraph graph to advance the onboarding stage automatically.
"""

from langchain_core.tools import tool
from pydantic import BaseModel, Field
from typing import Optional

from models.schemas import (
    OnboardingState, OnboardingStage,
    PersonalDetails, BankDetails,
    DocumentChecklist,
)
from graphs.onboarding_graph import (
    onboarding_graph, documents_complete, day_one_complete, daily_complete
)
from utils.store import get, save
from utils.progress import calculate_progress, get_next_steps


# ── Helpers ────────────────────────────────────────────────────────────────

def _run_graph(state: OnboardingState) -> OnboardingState:
    result = onboarding_graph.invoke(state)
    if isinstance(result, dict):
        return OnboardingState(**result)
    return result


def _state_summary(state: OnboardingState) -> dict:
    """Return a concise dict the LLM can reason about."""
    return {
        "candidate_id":       state.candidate_id,
        "stage":              state.stage.value,
        "progress_percent":   calculate_progress(state),
        "documents_complete": documents_complete(state),
        "day_one_complete":   day_one_complete(state),
        "daily_complete":     daily_complete(state),
        "offer_issued":       state.offer_letter_issued,
        "offer_accepted":     state.offer_accepted,
        "role_type":          state.role_type,
        "next_steps":         get_next_steps(state),
        "recent_notes":       state.notes[-3:],
    }


# ── Tool input schemas ─────────────────────────────────────────────────────

class CandidateId(BaseModel):
    candidate_id: str = Field(description="The unique candidate ID")


class UpdateDocsInput(BaseModel):
    candidate_id: str
    pay_slips: Optional[bool] = Field(None, description="Last 6 months pay slips submitted")
    relieving_letter: Optional[bool] = Field(None, description="Relieving letter submitted")
    last_3_payslips: Optional[bool] = Field(None, description="Last 3 pay slips submitted")
    bank_account_name: Optional[bool] = None
    bank_account_number: Optional[bool] = None
    bank_ifsc: Optional[bool] = None
    bank_name_branch: Optional[bool] = None


class BankInput(BaseModel):
    candidate_id: str
    account_holder_name: str
    account_number: str
    ifsc_code: str
    bank_name: str
    branch: str


class DayOneInput(BaseModel):
    candidate_id: str
    hr_round_completed: Optional[bool] = None
    training_completed: Optional[bool] = None
    department_intro_done: Optional[bool] = None
    contact_numbers_shared: Optional[bool] = None
    visiting_card_requested: Optional[bool] = None


class DailyInput(BaseModel):
    candidate_id: str
    daily_sheet_setup: Optional[bool] = None
    whatsapp_group_added: Optional[bool] = None
    signin_selfie_policy_acknowledged: Optional[bool] = None


class OfferResponseInput(BaseModel):
    candidate_id: str
    accepted: bool = Field(description="True if candidate accepts, False if they decline")


# ── Tools ──────────────────────────────────────────────────────────────────

@tool(args_schema=CandidateId)
def get_onboarding_status(candidate_id: str) -> dict:
    """
    Fetch the current onboarding status for a candidate.
    Use this before answering any question about progress, stage, or what's pending.
    """
    state = get(candidate_id)
    if not state:
        return {"error": f"Candidate '{candidate_id}' not found."}
    return _state_summary(state)


@tool(args_schema=UpdateDocsInput)
def mark_documents_submitted(
    candidate_id: str,
    pay_slips: Optional[bool] = None,
    relieving_letter: Optional[bool] = None,
    last_3_payslips: Optional[bool] = None,
    bank_account_name: Optional[bool] = None,
    bank_account_number: Optional[bool] = None,
    bank_ifsc: Optional[bool] = None,
    bank_name_branch: Optional[bool] = None,
) -> dict:
    """
    Mark one or more document checklist items as submitted.
    Call this when the candidate or HR confirms documents have been provided.
    Only pass fields that are being updated (leave others as None).
    """
    state = get(candidate_id)
    if not state:
        return {"error": f"Candidate '{candidate_id}' not found."}

    updates = {
        "pay_slips": pay_slips,
        "relieving_letter": relieving_letter,
        "last_3_payslips": last_3_payslips,
        "bank_account_name": bank_account_name,
        "bank_account_number": bank_account_number,
        "bank_ifsc": bank_ifsc,
        "bank_name_branch": bank_name_branch,
    }
    for field, value in updates.items():
        if value is not None:
            setattr(state.documents, field, value)

    updated = _run_graph(state)
    save(updated)
    return _state_summary(updated)


@tool(args_schema=BankInput)
def submit_bank_details(
    candidate_id: str,
    account_holder_name: str,
    account_number: str,
    ifsc_code: str,
    bank_name: str,
    branch: str,
) -> dict:
    """
    Record bank account details for a candidate and mark bank document flags as complete.
    """
    state = get(candidate_id)
    if not state:
        return {"error": f"Candidate '{candidate_id}' not found."}

    state.bank_details = BankDetails(
        account_holder_name=account_holder_name,
        account_number=account_number,
        ifsc_code=ifsc_code,
        bank_name=bank_name,
        branch=branch,
    )
    state.documents.bank_account_name   = True
    state.documents.bank_account_number = True
    state.documents.bank_ifsc           = True
    state.documents.bank_name_branch    = True

    updated = _run_graph(state)
    save(updated)
    return _state_summary(updated)


@tool(args_schema=OfferResponseInput)
def record_offer_response(candidate_id: str, accepted: bool) -> dict:
    """
    Record whether the candidate accepted or declined the offer letter.
    Use this when candidate communicates their decision.
    """
    state = get(candidate_id)
    if not state:
        return {"error": f"Candidate '{candidate_id}' not found."}
    if not state.offer_letter_issued:
        return {"error": "Offer letter has not been issued yet. Cannot record a response."}

    state.offer_accepted = accepted
    if not accepted:
        state.notes.append("Candidate declined the offer via chat agent.")
    updated = _run_graph(state)
    save(updated)
    return _state_summary(updated)


@tool(args_schema=DayOneInput)
def update_day_one_checklist(
    candidate_id: str,
    hr_round_completed: Optional[bool] = None,
    training_completed: Optional[bool] = None,
    department_intro_done: Optional[bool] = None,
    contact_numbers_shared: Optional[bool] = None,
    visiting_card_requested: Optional[bool] = None,
) -> dict:
    """
    Mark Day 1 activities as completed.
    Call this as HR confirms each Day 1 session is done.
    """
    state = get(candidate_id)
    if not state:
        return {"error": f"Candidate '{candidate_id}' not found."}

    updates = {
        "hr_round_completed":      hr_round_completed,
        "training_completed":      training_completed,
        "department_intro_done":   department_intro_done,
        "contact_numbers_shared":  contact_numbers_shared,
        "visiting_card_requested": visiting_card_requested,
    }
    for field, value in updates.items():
        if value is not None:
            setattr(state.day_one, field, value)

    updated = _run_graph(state)
    save(updated)
    return _state_summary(updated)


@tool(args_schema=DailyInput)
def update_daily_setup(
    candidate_id: str,
    daily_sheet_setup: Optional[bool] = None,
    whatsapp_group_added: Optional[bool] = None,
    signin_selfie_policy_acknowledged: Optional[bool] = None,
) -> dict:
    """
    Mark daily routine setup items as complete.
    Call this when HR confirms daily sheet, WhatsApp group, or selfie policy items are done.
    """
    state = get(candidate_id)
    if not state:
        return {"error": f"Candidate '{candidate_id}' not found."}

    updates = {
        "daily_sheet_setup":                  daily_sheet_setup,
        "whatsapp_group_added":               whatsapp_group_added,
        "signin_selfie_policy_acknowledged":  signin_selfie_policy_acknowledged,
    }
    for field, value in updates.items():
        if value is not None:
            setattr(state.daily, field, value)

    updated = _run_graph(state)
    save(updated)
    return _state_summary(updated)


# ── Tool registry ──────────────────────────────────────────────────────────

ONBOARDING_TOOLS = [
    get_onboarding_status,
    mark_documents_submitted,
    submit_bank_details,
    record_offer_response,
    update_day_one_checklist,
    update_daily_setup,
]