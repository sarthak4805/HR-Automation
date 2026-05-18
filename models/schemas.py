from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Literal
from enum import Enum




class OnboardingStage(str, Enum):
    DOCUMENT_COLLECTION = "document_collection"
    OFFER_INITIATED     = "offer_initiated"
    OFFER_ACCEPTED      = "offer_accepted"
    DAY_ONE             = "day_one"
    ACTIVE              = "active"
    COMPLETED           = "completed"




class DocumentChecklist(BaseModel):
    pay_slips: bool = False           # Last 6 months pay slips
    relieving_letter: bool = False    # Relieving letter (alternative)
    last_3_payslips: bool = False     # 3 months pay slips from last employer
    bank_account_name: bool = False
    bank_account_number: bool = False
    bank_ifsc: bool = False
    bank_name_branch: bool = False
    full_name: bool = False
    email_id: bool = False
    date_of_birth: bool = False
    phone_number: bool = False
    pan_card: bool = False
    aadhaar_card: bool = False


class DayOneChecklist(BaseModel):
    hr_round_completed: bool = False
    training_completed: bool = False
    department_intro_done: bool = False
    contact_numbers_shared: bool = False
    visiting_card_requested: bool = False   # Optional, field roles


class DailyChecklist(BaseModel):
    daily_sheet_setup: bool = False
    whatsapp_group_added: bool = False      # Marketing/field roles
    signin_selfie_policy_acknowledged: bool = False


class PersonalDetails(BaseModel):
    full_name: str
    email: str
    date_of_birth: str
    phone: str
    pan_card: str
    aadhaar_card: str


class BankDetails(BaseModel):
    account_holder_name: str
    account_number: str
    ifsc_code: str
    bank_name: str
    branch: str


# ── Main onboarding state (LangGraph state) ────────────────────────────────

class OnboardingState(BaseModel):
    candidate_id: str
    role_type: Literal["field", "office"] = "office"   # affects visiting card & selfie rules
    stage: OnboardingStage = OnboardingStage.DOCUMENT_COLLECTION

    personal_details: Optional[PersonalDetails] = None
    bank_details: Optional[BankDetails] = None

    documents: DocumentChecklist = Field(default_factory=DocumentChecklist)
    day_one: DayOneChecklist = Field(default_factory=DayOneChecklist)
    daily: DailyChecklist = Field(default_factory=DailyChecklist)

    offer_letter_issued: bool = False
    offer_accepted: bool = False
    notes: list[str] = Field(default_factory=list)


# ── Request / Response schemas ─────────────────────────────────────────────

class StartOnboardingRequest(BaseModel):
    candidate_id: str
    full_name: str
    email: str
    date_of_birth: str
    phone: str
    pan_card: str
    aadhaar_card: str
    role_type: Literal["field", "office"] = "office"


class UpdateDocumentsRequest(BaseModel):
    candidate_id: str
    pay_slips: Optional[bool] = None
    relieving_letter: Optional[bool] = None
    last_3_payslips: Optional[bool] = None
    bank_account_name: Optional[bool] = None
    bank_account_number: Optional[bool] = None
    bank_ifsc: Optional[bool] = None
    bank_name_branch: Optional[bool] = None


class UpdateBankDetailsRequest(BaseModel):
    candidate_id: str
    account_holder_name: str
    account_number: str
    ifsc_code: str
    bank_name: str
    branch: str


class UpdateDayOneRequest(BaseModel):
    candidate_id: str
    hr_round_completed: Optional[bool] = None
    training_completed: Optional[bool] = None
    department_intro_done: Optional[bool] = None
    contact_numbers_shared: Optional[bool] = None
    visiting_card_requested: Optional[bool] = None


class UpdateDailyRequest(BaseModel):
    candidate_id: str
    daily_sheet_setup: Optional[bool] = None
    whatsapp_group_added: Optional[bool] = None
    signin_selfie_policy_acknowledged: Optional[bool] = None


class AcceptOfferRequest(BaseModel):
    candidate_id: str
    accepted: bool


class OnboardingStatusResponse(BaseModel):
    candidate_id: str
    stage: OnboardingStage
    progress_percent: float
    documents_complete: bool
    day_one_complete: bool
    daily_complete: bool
    offer_letter_issued: bool
    offer_accepted: bool
    notes: list[str]
    next_steps: list[str]