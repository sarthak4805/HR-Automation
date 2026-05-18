"""
Google Meet Scheduler
Creates Google Calendar events with Meet links via Google Calendar API.

Uses the same OAuth2 credentials.json as email_service.py.
Scopes needed (add to credentials setup):
  https://www.googleapis.com/auth/calendar
  https://www.googleapis.com/auth/gmail.send
"""

import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar",
]
TOKEN_FILE       = "token.json"
CREDENTIALS_FILE = "credentials.json"
TIMEZONE         = "Asia/Kolkata"
COMPANY_NAME     = os.getenv("COMPANY_NAME", "LocalStreet")


def _get_calendar_service():
    """Authenticate and return Google Calendar API service."""
    creds = None

    if Path(TOKEN_FILE).exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not Path(CREDENTIALS_FILE).exists():
                raise FileNotFoundError(
                    "credentials.json not found. Download from Google Cloud Console."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return build("calendar", "v3", credentials=creds)


def _create_meet_event(
    summary: str,
    description: str,
    start_datetime: datetime,
    duration_minutes: int,
    attendee_emails: list[str],
) -> dict:
    """
    Create a Google Calendar event with an auto-generated Meet link.
    Returns dict with event id, meet link, start/end times.
    """
    try:
        service = _get_calendar_service()
        tz = ZoneInfo(TIMEZONE)

        start = start_datetime.replace(tzinfo=tz)
        end   = start + timedelta(minutes=duration_minutes)

        event = {
            "summary":     summary,
            "description": description,
            "start": {"dateTime": start.isoformat(), "timeZone": TIMEZONE},
            "end":   {"dateTime": end.isoformat(),   "timeZone": TIMEZONE},
            "attendees": [{"email": e} for e in attendee_emails],
            "conferenceData": {
                "createRequest": {
                    "requestId": f"{summary.replace(' ', '-')}-{int(start.timestamp())}",
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            },
            "reminders": {
                "useDefault": False,
                "overrides": [
                    {"method": "email",  "minutes": 60},
                    {"method": "popup",  "minutes": 10},
                ],
            },
        }

        created = service.events().insert(
            calendarId="primary",
            body=event,
            conferenceDataVersion=1,
            sendUpdates="all",       # sends Google Calendar invites to attendees
        ).execute()

        meet_link = (
            created.get("conferenceData", {})
                   .get("entryPoints", [{}])[0]
                   .get("uri", "")
        )

        return {
            "success":    True,
            "event_id":   created["id"],
            "meet_link":  meet_link,
            "start_time": start.isoformat(),
            "end_time":   end.isoformat(),
            "html_link":  created.get("htmlLink", ""),
        }

    except HttpError as e:
        return {"success": False, "error": str(e)}
    except FileNotFoundError as e:
        return {"success": False, "error": str(e)}


# ── Public scheduling functions ────────────────────────────────────────────

def schedule_hr_round(
    candidate_email: str,
    candidate_name: str,
    hr_email: str,
    joining_date_str: str,          # e.g. "2025-06-10"
    hour: int = 10,
    minute: int = 0,
) -> dict:
    """
    Schedule the Day 1 HR orientation on Google Meet.
    Default time: 10:00 AM IST on joining date.
    """
    joining_dt = datetime.strptime(joining_date_str, "%Y-%m-%d").replace(hour=hour, minute=minute)

    return _create_meet_event(
        summary=f"{COMPANY_NAME} — HR Orientation: {candidate_name}",
        description=(
            f"Welcome to {COMPANY_NAME}, {candidate_name}!\n\n"
            "Agenda:\n"
            "• Introduction to reporting manager and team\n"
            "• Leave policy and company policies\n"
            "• Any queries from the candidate\n\n"
            f"Candidate: {candidate_name} ({candidate_email})"
        ),
        start_datetime=joining_dt,
        duration_minutes=60,
        attendee_emails=[candidate_email, hr_email],
    )


def schedule_training_session(
    candidate_email: str,
    candidate_name: str,
    trainer_email: str,
    joining_date_str: str,
    hour: int = 11,
    minute: int = 30,
) -> dict:
    """
    Schedule the Day 1 training session on Google Meet.
    Default time: 11:30 AM IST on joining date (after HR round).
    """
    joining_dt = datetime.strptime(joining_date_str, "%Y-%m-%d").replace(hour=hour, minute=minute)

    return _create_meet_event(
        summary=f"{COMPANY_NAME} — Training Session: {candidate_name}",
        description=(
            f"Day 1 Training Session for {candidate_name}.\n\n"
            "Agenda:\n"
            "• Product/service overview\n"
            "• Tools and systems walkthrough\n"
            "• Introduction to related departments\n"
            "• Team contact numbers shared\n\n"
            f"Candidate: {candidate_name} ({candidate_email})"
        ),
        start_datetime=joining_dt,
        duration_minutes=90,
        attendee_emails=[candidate_email, trainer_email],
    )