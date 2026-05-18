"""
Dummy Data Seeder
─────────────────
Populates the in-memory store with realistic candidates at every
onboarding stage so all API endpoints work without a real database.

Run via:
  from utils.seeder import seed_dummy_data
  seed_dummy_data()

Or call POST /seed on startup (see routers/seed.py).

Candidates seeded:
  CAND-001  Aarav Sharma       — DOCUMENT_COLLECTION (partial docs)
  CAND-002  Priya Menon        — OFFER_INITIATED (all docs done)
  CAND-003  Rohan Desai        — OFFER_ACCEPTED (waiting for Day 1)
  CAND-004  Sneha Kulkarni     — DAY_ONE (in progress)
  CAND-005  Kiran Patil        — ACTIVE (daily setup pending) [field role]
  CAND-006  Divya Nair         — COMPLETED (fully onboarded)
  CAND-007  Arjun Mehta        — DOCUMENT_COLLECTION (just started)
"""

from models.schemas import (
    OnboardingState, OnboardingStage,
    PersonalDetails, BankDetails,
    DocumentChecklist, DayOneChecklist, DailyChecklist,
)
from utils.store import save, get


def seed_dummy_data(force: bool = False) -> dict:
    """
    Seed the in-memory store with dummy candidates.

    Args:
        force: if True, overwrite existing candidates with the same ID.

    Returns:
        dict with counts of seeded vs skipped candidates.
    """
    candidates = _build_candidates()
    seeded  = []
    skipped = []

    for state in candidates:
        if not force and get(state.candidate_id):
            skipped.append(state.candidate_id)
            continue
        save(state)
        seeded.append(state.candidate_id)

    return {
        "seeded":  seeded,
        "skipped": skipped,
        "total_in_store": len(seeded) + len(skipped),
    }


# ── Candidate builders ─────────────────────────────────────────────────────

def _build_candidates() -> list[OnboardingState]:
    return [
        _cand_001_partial_docs(),
        _cand_002_offer_initiated(),
        _cand_003_offer_accepted(),
        _cand_004_day_one_in_progress(),
        _cand_005_active_field_role(),
        _cand_006_completed(),
        _cand_007_just_started(),
    ]


def _personal(full_name, email, dob, phone, pan, aadhaar) -> PersonalDetails:
    return PersonalDetails(
        full_name=full_name,
        email=email,
        date_of_birth=dob,
        phone=phone,
        pan_card=pan,
        aadhaar_card=aadhaar,
    )


def _bank(holder, number, ifsc, bank_name, branch) -> BankDetails:
    return BankDetails(
        account_holder_name=holder,
        account_number=number,
        ifsc_code=ifsc,
        bank_name=bank_name,
        branch=branch,
    )


# ── CAND-001: Partial docs — missing bank details and pay slips ────────────

def _cand_001_partial_docs() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-001",
        role_type="office",
        stage=OnboardingStage.DOCUMENT_COLLECTION,
        personal_details=_personal(
            full_name="Aarav Sharma",
            email="aarav.sharma@example.com",
            dob="1995-04-12",
            phone="+91-9876543210",
            pan="ABCPS1234A",
            aadhaar="1234-5678-9012",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            # bank details NOT submitted yet
            # pay slips NOT submitted yet
        ),
    )
    state.notes.append("Onboarding started. Awaiting document submission.")
    state.notes.append("Candidate submitted personal details. Bank and pay slips pending.")
    return state


# ── CAND-002: All docs done — offer letter issued, awaiting acceptance ─────

def _cand_002_offer_initiated() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-002",
        role_type="office",
        stage=OnboardingStage.OFFER_INITIATED,
        personal_details=_personal(
            full_name="Priya Menon",
            email="priya.menon@example.com",
            dob="1998-08-25",
            phone="+91-9123456789",
            pan="BCDPM5678B",
            aadhaar="2345-6789-0123",
        ),
        bank_details=_bank(
            holder="Priya Menon",
            number="9876543210123456",
            ifsc="HDFC0001234",
            bank_name="HDFC Bank",
            branch="Andheri West, Mumbai",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            pay_slips=True,
            bank_account_name=True,
            bank_account_number=True,
            bank_ifsc=True,
            bank_name_branch=True,
        ),
        offer_letter_issued=True,
    )
    state.notes.append("All documents verified. Offer initiation in progress.")
    state.notes.append("Offer letter issued to candidate.")
    state.notes.append("Offer letter PDF generated: offer_letters/offer_letter_CAND-002.pdf")
    return state


# ── CAND-003: Offer accepted — waiting for Day 1 scheduling ───────────────

def _cand_003_offer_accepted() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-003",
        role_type="office",
        stage=OnboardingStage.OFFER_ACCEPTED,
        personal_details=_personal(
            full_name="Rohan Desai",
            email="sarthakshirke331@gmail.com",
            dob="1993-11-30",
            phone="+91-9988776655",
            pan="CDEDR7890C",
            aadhaar="3456-7890-1234",
        ),
        bank_details=_bank(
            holder="Rohan Desai",
            number="1234567890987654",
            ifsc="ICIC0005678",
            bank_name="ICICI Bank",
            branch="Bandra East, Mumbai",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            relieving_letter=True,
            last_3_payslips=True,        # used alternative pay slip option
            bank_account_name=True,
            bank_account_number=True,
            bank_ifsc=True,
            bank_name_branch=True,
        ),
        offer_letter_issued=True,
        offer_accepted=True,
    )
    state.notes.append("All documents verified. Offer initiation in progress.")
    state.notes.append("Offer letter issued to candidate.")
    state.notes.append("Offer accepted. Candidate scheduled for Day 1.")
    state.notes.append("HR Meet: https://meet.google.com/dummy-hr-rohan")
    state.notes.append("Training Meet: https://meet.google.com/dummy-train-rohan")
    return state


# ── CAND-004: Day 1 in progress — HR done, training pending ───────────────

def _cand_004_day_one_in_progress() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-004",
        role_type="office",
        stage=OnboardingStage.DAY_ONE,
        personal_details=_personal(
            full_name="Sneha Kulkarni",
            email="sneha.kulkarni@example.com",
            dob="1996-03-18",
            phone="+91-9012345678",
            pan="DEFSK2345D",
            aadhaar="4567-8901-2345",
        ),
        bank_details=_bank(
            holder="Sneha Kulkarni",
            number="5678901234567890",
            ifsc="SBIN0009876",
            bank_name="State Bank of India",
            branch="Dadar, Mumbai",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            pay_slips=True,
            bank_account_name=True,
            bank_account_number=True,
            bank_ifsc=True,
            bank_name_branch=True,
        ),
        day_one=DayOneChecklist(
            hr_round_completed=True,        # done
            training_completed=False,       # pending
            department_intro_done=False,    # pending
            contact_numbers_shared=False,   # pending
        ),
        offer_letter_issued=True,
        offer_accepted=True,
    )
    state.notes.append("Offer accepted. Candidate scheduled for Day 1.")
    state.notes.append("Day 1 onboarding started.")
    state.notes.append("HR round on Google Meet completed.")
    state.notes.append("Day 1 pending: Training session, Department introduction, Team contact numbers shared")
    return state


# ── CAND-005: Field role — Day 1 done, daily setup partially done ──────────

def _cand_005_active_field_role() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-005",
        role_type="field",
        stage=OnboardingStage.ACTIVE,
        personal_details=_personal(
            full_name="Kiran Patil",
            email="kiran.patil@example.com",
            dob="1991-07-09",
            phone="+91-8765432109",
            pan="EFGKP3456E",
            aadhaar="5678-9012-3456",
        ),
        bank_details=_bank(
            holder="Kiran Patil",
            number="6789012345678901",
            ifsc="AXIS0001122",
            bank_name="Axis Bank",
            branch="Thane West",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            pay_slips=True,
            bank_account_name=True,
            bank_account_number=True,
            bank_ifsc=True,
            bank_name_branch=True,
        ),
        day_one=DayOneChecklist(
            hr_round_completed=True,
            training_completed=True,
            department_intro_done=True,
            contact_numbers_shared=True,
        ),
        daily=DailyChecklist(
            daily_sheet_setup=True,
            whatsapp_group_added=False,               # pending
            signin_selfie_policy_acknowledged=False,  # pending
        ),
        offer_letter_issued=True,
        offer_accepted=True,
    )
    state.notes.append("Day 1 activities completed.")
    state.notes.append("Employee is now active. Daily task setup in progress.")
    state.notes.append("Daily setup pending: Added to WhatsApp group, Sign-in/sign-out selfie policy acknowledged")
    return state


# ── CAND-006: Fully completed ──────────────────────────────────────────────

def _cand_006_completed() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-006",
        role_type="office",
        stage=OnboardingStage.COMPLETED,
        personal_details=_personal(
            full_name="Divya Nair",
            email="divya.nair@example.com",
            dob="1994-12-01",
            phone="+91-7654321098",
            pan="FGHDN4567F",
            aadhaar="6789-0123-4567",
        ),
        bank_details=_bank(
            holder="Divya Nair",
            number="7890123456789012",
            ifsc="KOTAK0003344",
            bank_name="Kotak Mahindra Bank",
            branch="Powai, Mumbai",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            pay_slips=True,
            bank_account_name=True,
            bank_account_number=True,
            bank_ifsc=True,
            bank_name_branch=True,
        ),
        day_one=DayOneChecklist(
            hr_round_completed=True,
            training_completed=True,
            department_intro_done=True,
            contact_numbers_shared=True,
        ),
        daily=DailyChecklist(
            daily_sheet_setup=True,
            whatsapp_group_added=True,
            signin_selfie_policy_acknowledged=True,
        ),
        offer_letter_issued=True,
        offer_accepted=True,
    )
    state.notes.append("Day 1 activities completed.")
    state.notes.append("Employee is now active. Daily task setup in progress.")
    state.notes.append("Onboarding fully completed!")
    return state


# ── CAND-007: Just started — only personal details submitted ──────────────

def _cand_007_just_started() -> OnboardingState:
    state = OnboardingState(
        candidate_id="CAND-007",
        role_type="field",
        stage=OnboardingStage.DOCUMENT_COLLECTION,
        personal_details=_personal(
            full_name="Arjun Mehta",
            email="arjun.mehta@example.com",
            dob="2000-05-22",
            phone="+91-6543210987",
            pan="GHIAM5678G",
            aadhaar="7890-1234-5678",
        ),
        documents=DocumentChecklist(
            full_name=True,
            email_id=True,
            date_of_birth=True,
            phone_number=True,
            pan_card=True,
            aadhaar_card=True,
            # everything else pending
        ),
    )
    state.notes.append("Onboarding started. Awaiting document submission.")
    return state