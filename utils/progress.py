from models.schemas import OnboardingState, OnboardingStage
from graphs.onboarding_graph import (
    documents_complete, day_one_complete, daily_complete
)


def calculate_progress(state: OnboardingState) -> float:
    """Return overall onboarding completion percentage."""
    steps = [
        # Documents (7 items)
        state.documents.pay_slips or (state.documents.relieving_letter and state.documents.last_3_payslips),
        state.documents.bank_account_name,
        state.documents.bank_account_number,
        state.documents.bank_ifsc,
        state.documents.bank_name_branch,
        state.personal_details is not None,
        # Offer
        state.offer_letter_issued,
        state.offer_accepted,
        # Day 1 (4 items)
        state.day_one.hr_round_completed,
        state.day_one.training_completed,
        state.day_one.department_intro_done,
        state.day_one.contact_numbers_shared,
        # Daily
        state.daily.daily_sheet_setup,
    ]

    if state.role_type == "field":
        steps += [
            state.daily.whatsapp_group_added,
            state.daily.signin_selfie_policy_acknowledged,
        ]

    completed = sum(1 for s in steps if s)
    return round((completed / len(steps)) * 100, 1)


def get_next_steps(state: OnboardingState) -> list[str]:
    """Return human-readable list of what to do next."""
    steps = []

    if state.stage == OnboardingStage.DOCUMENT_COLLECTION:
        docs = state.documents
        if not (docs.pay_slips or (docs.relieving_letter and docs.last_3_payslips)):
            steps.append("Submit pay slips (last 6 months) OR relieving letter + 3 months pay slips")
        if not docs.bank_account_name:
            steps.append("Provide bank account holder name")
        if not docs.bank_account_number:
            steps.append("Provide bank account number")
        if not docs.bank_ifsc:
            steps.append("Provide bank IFSC code")
        if not docs.bank_name_branch:
            steps.append("Provide bank name & branch")
        if state.personal_details is None:
            steps.append("Submit personal details (name, email, DOB, phone, PAN, Aadhaar)")

    elif state.stage == OnboardingStage.OFFER_INITIATED:
        steps.append("Offer letter has been issued — awaiting candidate acceptance")

    elif state.stage == OnboardingStage.OFFER_ACCEPTED:
        steps.append("Schedule Day 1 HR round on Google Meet")
        steps.append("Schedule training session with concerned team")

    elif state.stage == OnboardingStage.DAY_ONE:
        if not state.day_one.hr_round_completed:
            steps.append("Complete HR round on Google Meet")
        if not state.day_one.training_completed:
            steps.append("Complete training session")
        if not state.day_one.department_intro_done:
            steps.append("Complete department introductions")
        if not state.day_one.contact_numbers_shared:
            steps.append("Share team contact numbers with employee")

    elif state.stage == OnboardingStage.ACTIVE:
        if not state.daily.daily_sheet_setup:
            steps.append("Set up mandatory daily work sheet")
        if state.role_type == "field":
            if not state.daily.whatsapp_group_added:
                steps.append("Add employee to WhatsApp attendance group")
            if not state.daily.signin_selfie_policy_acknowledged:
                steps.append("Acknowledge sign-in/sign-out selfie policy")

    elif state.stage == OnboardingStage.COMPLETED:
        steps.append("Onboarding complete! Employee is fully set up.")

    return steps