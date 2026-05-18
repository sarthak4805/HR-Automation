from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional
from models.schemas import (
    OnboardingState, OnboardingStage, PersonalDetails, BankDetails,
    StartOnboardingRequest, UpdateDocumentsRequest, UpdateBankDetailsRequest,
    UpdateDayOneRequest, UpdateDailyRequest, AcceptOfferRequest,
    OnboardingStatusResponse,
)
from graphs.onboarding_graph import onboarding_graph, documents_complete, day_one_complete, daily_complete
from utils.store import save, get, all_candidates, delete
from utils.progress import calculate_progress, get_next_steps
from utils.offer_letter import generate_offer_letter
from utils.email_service import (
    send_documents_reminder,
    send_offer_letter_email,
    send_offer_accepted_email,
    send_day_one_reminder,
    send_onboarding_complete,
)
from utils.meet_scheduler import schedule_hr_round, schedule_training_session

router = APIRouter()

HR_EMAIL      = "hr@localstreet.in"
TRAINER_EMAIL = "training@localstreet.in"


def _run_graph(state: OnboardingState) -> OnboardingState:
    result = onboarding_graph.invoke(state)
    if isinstance(result, dict):
        return OnboardingState(**result)
    return result


def _build_status(state: OnboardingState) -> OnboardingStatusResponse:
    return OnboardingStatusResponse(
        candidate_id=state.candidate_id,
        stage=state.stage,
        progress_percent=calculate_progress(state),
        documents_complete=documents_complete(state),
        day_one_complete=day_one_complete(state),
        daily_complete=daily_complete(state),
        offer_letter_issued=state.offer_letter_issued,
        offer_accepted=state.offer_accepted,
        notes=state.notes[-5:],
        next_steps=get_next_steps(state),
    )


@router.post("/start", response_model=OnboardingStatusResponse)
def start_onboarding(req: StartOnboardingRequest):
    """Register a new candidate and begin the onboarding process."""
    if get(req.candidate_id):
        raise HTTPException(400, f"Candidate {req.candidate_id} already exists.")
    state = OnboardingState(
        candidate_id=req.candidate_id,
        role_type=req.role_type,
        personal_details=PersonalDetails(
            full_name=req.full_name, email=req.email,
            date_of_birth=req.date_of_birth, phone=req.phone,
            pan_card=req.pan_card, aadhaar_card=req.aadhaar_card,
        )
    )
    state.documents.full_name = True
    state.documents.email_id = True
    state.documents.date_of_birth = True
    state.documents.phone_number = True
    state.documents.pan_card = True
    state.documents.aadhaar_card = True
    updated = _run_graph(state)
    save(updated)
    return _build_status(updated)


@router.get("/{candidate_id}/status", response_model=OnboardingStatusResponse)
def get_status(candidate_id: str):
    state = get(candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {candidate_id} not found.")
    return _build_status(state)


@router.patch("/documents", response_model=OnboardingStatusResponse)
def update_documents(req: UpdateDocumentsRequest):
    """Mark document checklist items as submitted."""
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    for field, value in req.model_dump(exclude={"candidate_id"}, exclude_none=True).items():
        setattr(state.documents, field, value)
    updated = _run_graph(state)
    save(updated)
    return _build_status(updated)


@router.post("/bank-details", response_model=OnboardingStatusResponse)
def submit_bank_details(req: UpdateBankDetailsRequest):
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    state.bank_details = BankDetails(
        account_holder_name=req.account_holder_name,
        account_number=req.account_number,
        ifsc_code=req.ifsc_code,
        bank_name=req.bank_name,
        branch=req.branch,
    )
    state.documents.bank_account_name = True
    state.documents.bank_account_number = True
    state.documents.bank_ifsc = True
    state.documents.bank_name_branch = True
    updated = _run_graph(state)
    save(updated)
    return _build_status(updated)


@router.post("/offer-response", response_model=OnboardingStatusResponse)
def offer_response(req: AcceptOfferRequest, background_tasks: BackgroundTasks):
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    if not state.offer_letter_issued:
        raise HTTPException(400, "Offer letter has not been issued yet.")
    state.offer_accepted = req.accepted
    if not req.accepted:
        state.notes.append("Candidate declined the offer.")
    else:
        if state.personal_details:
            background_tasks.add_task(
                send_offer_accepted_email,
                to=state.personal_details.email,
                name=state.personal_details.full_name,
                joining_date="To be confirmed",
            )
    updated = _run_graph(state)
    save(updated)
    return _build_status(updated)


@router.patch("/day-one", response_model=OnboardingStatusResponse)
def update_day_one(req: UpdateDayOneRequest):
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    for field, value in req.model_dump(exclude={"candidate_id"}, exclude_none=True).items():
        setattr(state.day_one, field, value)
    updated = _run_graph(state)
    save(updated)
    return _build_status(updated)


@router.patch("/daily-setup", response_model=OnboardingStatusResponse)
def update_daily(req: UpdateDailyRequest, background_tasks: BackgroundTasks):
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    for field, value in req.model_dump(exclude={"candidate_id"}, exclude_none=True).items():
        setattr(state.daily, field, value)
    updated = _run_graph(state)
    if updated.stage == OnboardingStage.COMPLETED and state.personal_details:
        background_tasks.add_task(
            send_onboarding_complete,
            to=state.personal_details.email,
            name=state.personal_details.full_name,
        )
    save(updated)
    return _build_status(updated)


# ── NEW: Issue offer letter ────────────────────────────────────────────────

class IssueOfferRequest(BaseModel):
    candidate_id: str
    role: str
    joining_date: str
    ctc: Optional[str] = "As discussed"


@router.post("/issue-offer", response_model=OnboardingStatusResponse)
def issue_offer(req: IssueOfferRequest, background_tasks: BackgroundTasks):
    """Generate offer letter PDF and email it to the candidate."""
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    if not documents_complete(state):
        raise HTTPException(400, "Documents not complete yet.")
    if not state.personal_details:
        raise HTTPException(400, "Personal details missing.")

    pdf_path = generate_offer_letter(
        candidate_id=req.candidate_id,
        full_name=state.personal_details.full_name,
        email=state.personal_details.email,
        role=req.role,
        role_type=state.role_type,
        joining_date=req.joining_date,
        ctc=req.ctc,
    )
    state.offer_letter_issued = True
    state.notes.append(f"Offer letter PDF generated: {pdf_path}")

    background_tasks.add_task(
        send_offer_letter_email,
        to=state.personal_details.email,
        name=state.personal_details.full_name,
        role=req.role,
        joining_date=req.joining_date,
        pdf_path=pdf_path,
    )
    updated = _run_graph(state)
    save(updated)
    return _build_status(updated)


# ── NEW: Document reminder email ───────────────────────────────────────────

@router.post("/{candidate_id}/remind-documents")
def remind_documents(candidate_id: str, background_tasks: BackgroundTasks):
    """Send email reminder to candidate about missing documents."""
    state = get(candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {candidate_id} not found.")
    if not state.personal_details:
        raise HTTPException(400, "No email on file to send reminder.")
    missing = get_next_steps(state)
    background_tasks.add_task(
        send_documents_reminder,
        to=state.personal_details.email,
        name=state.personal_details.full_name,
        missing_items=missing,
    )
    return {"message": f"Document reminder email queued for {state.personal_details.email}"}


# ── NEW: Schedule Google Meet sessions ─────────────────────────────────────

class ScheduleMeetRequest(BaseModel):
    candidate_id: str
    joining_date: str
    hr_email: Optional[str] = HR_EMAIL
    trainer_email: Optional[str] = TRAINER_EMAIL
    hr_hour: Optional[int] = 10
    training_hour: Optional[int] = 11


@router.post("/schedule-meets")
def schedule_meets(req: ScheduleMeetRequest, background_tasks: BackgroundTasks):
    """Schedule HR round + Training session on Google Meet and email links to candidate."""
    state = get(req.candidate_id)
    if not state:
        raise HTTPException(404, f"Candidate {req.candidate_id} not found.")
    if not state.offer_accepted:
        raise HTTPException(400, "Offer has not been accepted yet.")
    if not state.personal_details:
        raise HTTPException(400, "Personal details missing.")

    pd = state.personal_details

    hr_result = schedule_hr_round(
        candidate_email=pd.email,
        candidate_name=pd.full_name,
        hr_email=req.hr_email,
        joining_date_str=req.joining_date,
        hour=req.hr_hour,
    )
    training_result = schedule_training_session(
        candidate_email=pd.email,
        candidate_name=pd.full_name,
        trainer_email=req.trainer_email,
        joining_date_str=req.joining_date,
        hour=req.training_hour,
        minute=30,
    )

    hr_link       = hr_result.get("meet_link", "")
    training_link = training_result.get("meet_link", "")

    state.notes.append(f"HR Meet: {hr_link}")
    state.notes.append(f"Training Meet: {training_link}")
    save(state)

    if hr_link and training_link:
        background_tasks.add_task(
            send_day_one_reminder,
            to=pd.email,
            name=pd.full_name,
            hr_meet_link=hr_link,
            training_meet_link=training_link,
            joining_date=req.joining_date,
        )

    return {
        "message": "Meets scheduled. Day 1 email queued.",
        "hr_round": hr_result,
        "training_session": training_result,
    }


@router.get("/", response_model=list[OnboardingStatusResponse])
def list_all():
    return [_build_status(s) for s in all_candidates()]


@router.delete("/{candidate_id}")
def delete_candidate(candidate_id: str):
    if not delete(candidate_id):
        raise HTTPException(404, f"Candidate {candidate_id} not found.")
    return {"message": f"Candidate {candidate_id} removed."}