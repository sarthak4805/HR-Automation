# HR Onboarding Automation — Setup & Implementation Guide

## Table of Contents
1. Project Overview
2. Tech Stack
3. Project Structure
4. Setup Instructions
5. Implementation Details
6. API Reference
7. Agent Capabilities
8. Dummy Data Reference

---

## 1. Project Overview

This project automates the full employee onboarding lifecycle at LocalStreet.
Instead of HR manually tracking documents, sending reminders, and updating
spreadsheets, this API handles the entire workflow — from a candidate's first
document submission to their Day 1 completion — through a structured state
machine backed by an AI chat agent.

**Core idea:**
- LangGraph manages the onboarding stages as a graph with conditional transitions
- FastAPI exposes the graph as a REST API
- Groq LLM (llama-3.3-70b) sits on top as a conversational HR agent
- HR staff can type plain English and the agent figures out which graph action to call

**Onboarding stages (in order):** DOCUMENT_COLLECTION → OFFER_INITIATED → OFFER_ACCEPTED → DAY_ONE → ACTIVE → COMPLETED


---

## 4. Setup Instructions

### Step 1 — Clone / extract the project

```bash
cd your_workspace
# extract the zip or copy the folder
```

### Step 2 — Create a virtual environment

```bash
python -m venv venv

# Mac / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in:

```env
GROQ_API_KEY=your_groq_api_key_here

```


### Step 5 — Run the server

```bash
uvicorn main:app --reload
```

`main.py` calls `seed_dummy_data()` on startup so the store is always
pre-populated. The `/dev/reset` endpoint wipes and re-seeds during a demo.

### 5.5 Progress Calculation

`utils/progress.py` calculates a percentage from individual checklist booleans:

```python
steps = [
    pay_slips_ok, bank_name, bank_number, bank_ifsc, bank_branch,
    personal_details_present, offer_issued, offer_accepted,
    hr_round, training, dept_intro, contacts_shared, daily_sheet
]
# field roles get 2 extra steps: whatsapp_group, selfie_policy
progress = (completed_count / total_steps) * 100
```

This drives the `progress_percent` field in every status response.

---

## 6. API Reference

### Core Onboarding

| Method | Endpoint | Description |
|---|---|---|
| POST | `/onboarding/start` | Register new candidate |
| GET | `/onboarding/{id}/status` | Get full onboarding status |
| GET | `/onboarding/` | List all candidates |
| PATCH | `/onboarding/documents` | Submit document checklist items |
| POST | `/onboarding/bank-details` | Submit bank account details |
| POST | `/onboarding/offer-response` | Accept or decline offer |
| POST | `/onboarding/issue-offer` | Generate offer letter PDF + email |
| PATCH | `/onboarding/day-one` | Update Day 1 checklist |
| PATCH | `/onboarding/daily-setup` | Update daily setup checklist |
| POST | `/onboarding/schedule-meets` | Schedule HR + training Google Meet |
| POST | `/onboarding/{id}/remind-documents` | Send document reminder email |
| DELETE | `/onboarding/{id}` | Remove candidate |

### Groq Agent

| Method | Endpoint | Description |
|---|---|---|
| POST | `/agent/chat` | Single-turn chat (stateless) |
| POST | `/agent/chat/session` | Multi-turn chat (pass history) |
| GET | `/agent/advice/{id}` | Standalone next-steps advice |

### Dev / Seed

| Method | Endpoint | Description |
|---|---|---|
| POST | `/dev/seed` | Seed dummy candidates |
| POST | `/dev/reset` | Wipe + re-seed fresh data |
| DELETE | `/dev/clear` | Wipe store completely |

---

## 7. Agent Capabilities

**Plain English document update:**
```json
POST /agent/chat
{
  "message": "Rahul submitted his HDFC bank details — account 9876543210, IFSC HDFC0001234",
  "candidate_id": "CAND-001"
}
```
Agent calls `submit_bank_details`, graph re-runs, stage advances if complete,
reply explains what happens next.

**Status check:**
```json
{
  "message": "What is still pending for Aarav?",
  "candidate_id": "CAND-001"
}
```
Agent calls `get_onboarding_status`, reads pending items, replies in plain
English listing exactly what is missing and why.

**Day 1 update:**
```json
{
  "message": "Sneha finished her training session and we shared team contacts",
  "candidate_id": "CAND-004"
}
```
Agent calls `update_day_one_checklist` with training_completed=True and
contact_numbers_shared=True. If all Day 1 items are now done, stage moves
to ACTIVE automatically.

**Multi-turn session:**
```json
POST /agent/chat/session
{
  "message": "Is the offer letter out for Priya?",
  "candidate_id": "CAND-002",
  "history": []
}
```
Returns updated `history` array. Pass it back on the next turn for full
conversation memory.

**Standalone advice (for dashboards):**
---



## 8. Dummy Data Reference

Use these in Swagger UI or Postman to test without creating new candidates.

### CAND-001 — Aarav Sharma (partial docs)
- Missing: bank details, pay slips
- Test: `PATCH /onboarding/documents` with pay_slips=true
- Then: `POST /onboarding/bank-details` — watch stage advance to OFFER_INITIATED

### CAND-002 — Priya Menon (offer initiated)
- Offer letter issued, waiting for acceptance
- Test: `POST /onboarding/offer-response` with accepted=true
- Stage moves to OFFER_ACCEPTED

### CAND-003 — Rohan Desai (offer accepted)
- Used relieving letter + 3 pay slips option
- Test: `POST /onboarding/schedule-meets` to create Google Meet links
- Test: `PATCH /onboarding/day-one` to start Day 1

### CAND-004 — Sneha Kulkarni (Day 1 in progress)
- HR round done, training + dept intro + contacts pending
- Test: `PATCH /onboarding/day-one` with all remaining items = true
- Stage moves to ACTIVE

### CAND-005 — Kiran Patil (field role, active)
- Daily sheet done, WhatsApp group and selfie policy pending
- Test: `PATCH /onboarding/daily-setup` with both field items = true
- Stage moves to COMPLETED

### CAND-006 — Divya Nair (completed)
- Fully onboarded office role
- Test: `GET /onboarding/CAND-006/status` — shows 100% progress
- Test: `GET /agent/advice/CAND-006` — AI says onboarding is complete

### CAND-007 — Arjun Mehta (just started, field role)
- Only personal details submitted
- Test: full flow from scratch — documents → bank → offer → Day 1 → daily
- Field role: requires WhatsApp group + selfie policy at the end