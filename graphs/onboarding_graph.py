"""
LangGraph Onboarding Graph
──────────────────────────
Nodes  : collect_documents → validate_documents → initiate_offer →
         accept_offer → day_one_onboarding → setup_daily_tasks → completed
Edges  : conditional transitions based on checklist completion flags
"""

from langgraph.graph import StateGraph, END
from models.schemas import OnboardingState, OnboardingStage, DocumentChecklist


# ── Helper: check if pay-slip requirement is satisfied ────────────────────

def _payslip_ok(docs: DocumentChecklist) -> bool:
    """
    Two valid combinations:
      Option A – 6 months pay slips
      Option B – relieving letter + 3 months pay slips
    """
    return docs.pay_slips or (docs.relieving_letter and docs.last_3_payslips)


def _bank_ok(docs: DocumentChecklist) -> bool:
    return all([
        docs.bank_account_name,
        docs.bank_account_number,
        docs.bank_ifsc,
        docs.bank_name_branch,
    ])


def _personal_ok(state: OnboardingState) -> bool:
    return state.personal_details is not None


def documents_complete(state: OnboardingState) -> bool:
    docs = state.documents
    return _payslip_ok(docs) and _bank_ok(docs) and _personal_ok(state)


def day_one_complete(state: OnboardingState) -> bool:
    d = state.day_one
    base = d.hr_round_completed and d.training_completed and \
           d.department_intro_done and d.contact_numbers_shared
    if state.role_type == "field":
        return base  # visiting card is optional (on reporting manager request)
    return base


def daily_complete(state: OnboardingState) -> bool:
    d = state.daily
    base = d.daily_sheet_setup
    if state.role_type == "field":
        return base and d.whatsapp_group_added and d.signin_selfie_policy_acknowledged
    return base


# ── Node functions ─────────────────────────────────────────────────────────

def collect_documents(state: OnboardingState) -> OnboardingState:
    """Entry node — ensure we are in document collection stage."""
    if state.stage == OnboardingStage.DOCUMENT_COLLECTION:
        state.notes.append("Onboarding started. Awaiting document submission.")
    return state


def validate_documents(state: OnboardingState) -> OnboardingState:
    """Validate all required documents are submitted."""
    if documents_complete(state):
        state.stage = OnboardingStage.OFFER_INITIATED
        state.notes.append("All documents verified. Offer initiation in progress.")
    else:
        missing = _get_missing_documents(state)
        state.notes.append(f"Documents incomplete. Missing: {', '.join(missing)}")
    return state


def initiate_offer(state: OnboardingState) -> OnboardingState:
    """Issue the offer letter once documents are validated."""
    if state.stage == OnboardingStage.OFFER_INITIATED and not state.offer_letter_issued:
        state.offer_letter_issued = True
        state.notes.append("Offer letter issued to candidate.")
    return state


def accept_offer(state: OnboardingState) -> OnboardingState:
    """Transition stage when candidate accepts the offer."""
    if state.offer_accepted:
        state.stage = OnboardingStage.OFFER_ACCEPTED
        state.notes.append("Offer accepted. Candidate scheduled for Day 1.")
    else:
        state.notes.append("Awaiting offer acceptance from candidate.")
    return state


def day_one_onboarding(state: OnboardingState) -> OnboardingState:
    """Track Day 1 activities."""
    if state.stage == OnboardingStage.OFFER_ACCEPTED:
        state.stage = OnboardingStage.DAY_ONE
        state.notes.append("Day 1 onboarding started.")

    if day_one_complete(state):
        state.notes.append("Day 1 activities completed.")
    else:
        missing = _get_missing_day_one(state)
        state.notes.append(f"Day 1 pending: {', '.join(missing)}")
    return state


def setup_daily_tasks(state: OnboardingState) -> OnboardingState:
    """Setup mandatory daily routines."""
    if state.stage == OnboardingStage.DAY_ONE and day_one_complete(state):
        state.stage = OnboardingStage.ACTIVE
        state.notes.append("Employee is now active. Daily task setup in progress.")

    if daily_complete(state):
        state.stage = OnboardingStage.COMPLETED
        state.notes.append("Onboarding fully completed!")
    else:
        missing = _get_missing_daily(state)
        state.notes.append(f"Daily setup pending: {', '.join(missing)}")
    return state


# ── Conditional edge routing ───────────────────────────────────────────────

def route_after_validate(state: OnboardingState) -> str:
    if documents_complete(state):
        return "initiate_offer"
    return END  # wait for more documents


def route_after_offer(state: OnboardingState) -> str:
    if state.offer_accepted:
        return "accept_offer"
    return END  # wait for candidate to accept


def route_after_day_one(state: OnboardingState) -> str:
    if day_one_complete(state):
        return "setup_daily_tasks"
    return END  # wait for all day-one items


def route_after_daily(state: OnboardingState) -> str:
    if daily_complete(state):
        return END  # onboarding complete
    return END


# ── Missing item helpers ───────────────────────────────────────────────────

def _get_missing_documents(state: OnboardingState) -> list[str]:
    docs = state.documents
    missing = []
    if not _payslip_ok(docs):
        missing.append("Pay slips (6 months) OR relieving letter + 3 months pay slips")
    if not docs.bank_account_name:
        missing.append("Bank account holder name")
    if not docs.bank_account_number:
        missing.append("Bank account number")
    if not docs.bank_ifsc:
        missing.append("IFSC code")
    if not docs.bank_name_branch:
        missing.append("Bank name & branch")
    if not _personal_ok(state):
        missing.append("Personal details (name, email, DOB, phone, PAN, Aadhaar)")
    return missing


def _get_missing_day_one(state: OnboardingState) -> list[str]:
    d = state.day_one
    missing = []
    if not d.hr_round_completed:
        missing.append("HR round on Google Meet")
    if not d.training_completed:
        missing.append("Training session")
    if not d.department_intro_done:
        missing.append("Department introduction")
    if not d.contact_numbers_shared:
        missing.append("Team contact numbers shared")
    return missing


def _get_missing_daily(state: OnboardingState) -> list[str]:
    d = state.daily
    missing = []
    if not d.daily_sheet_setup:
        missing.append("Daily sheet setup")
    if state.role_type == "field":
        if not d.whatsapp_group_added:
            missing.append("Added to WhatsApp group")
        if not d.signin_selfie_policy_acknowledged:
            missing.append("Sign-in/sign-out selfie policy acknowledged")
    return missing


# ── Build the graph ────────────────────────────────────────────────────────

def build_onboarding_graph():
    graph = StateGraph(OnboardingState)

    graph.add_node("collect_documents",  collect_documents)
    graph.add_node("validate_documents", validate_documents)
    graph.add_node("initiate_offer",     initiate_offer)
    graph.add_node("accept_offer",       accept_offer)
    graph.add_node("day_one_onboarding", day_one_onboarding)
    graph.add_node("setup_daily_tasks",  setup_daily_tasks)

    graph.set_entry_point("collect_documents")

    graph.add_edge("collect_documents", "validate_documents")

    graph.add_conditional_edges(
        "validate_documents",
        route_after_validate,
        {"initiate_offer": "initiate_offer", END: END}
    )

    graph.add_conditional_edges(
        "initiate_offer",
        route_after_offer,
        {"accept_offer": "accept_offer", END: END}
    )

    graph.add_edge("accept_offer", "day_one_onboarding")

    graph.add_conditional_edges(
        "day_one_onboarding",
        route_after_day_one,
        {"setup_daily_tasks": "setup_daily_tasks", END: END}
    )

    graph.add_conditional_edges(
        "setup_daily_tasks",
        route_after_daily,
        {END: END}
    )

    return graph.compile()


# Singleton compiled graph
onboarding_graph = build_onboarding_graph()