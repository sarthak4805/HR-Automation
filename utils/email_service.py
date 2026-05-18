"""
Email Notification Service
Sends transactional onboarding emails via Gmail API (OAuth2).

Setup:
  1. Go to https://console.cloud.google.com
  2. Create a project → Enable Gmail API
  3. Create OAuth2 credentials (Desktop app) → Download as credentials.json
  4. Place credentials.json in the project root
  5. First run will open browser for consent → saves token.json

Env vars (put in .env):
  GMAIL_SENDER_EMAIL = hr@localstreet.in
  COMPANY_NAME       = LocalStreet
"""

import os
import base64
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

SCOPES          = ["https://www.googleapis.com/auth/gmail.send"]
TOKEN_FILE      = "token.json"
CREDENTIALS_FILE = "credentials.json"
COMPANY_NAME    = os.getenv("COMPANY_NAME", "LocalStreet")
SENDER_EMAIL    = os.getenv("GMAIL_SENDER_EMAIL", "hr@localstreet.in")


def _get_gmail_service():
    """Authenticate and return Gmail API service."""
    creds = None

    if Path(TOKEN_FILE).exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not Path(CREDENTIALS_FILE).exists():
                raise FileNotFoundError(
                    "credentials.json not found. Download it from Google Cloud Console "
                    "(APIs & Services → Credentials → OAuth 2.0 Client IDs)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def _send_email(to: str, subject: str, html_body: str, attachment_path: str = None):
    """Core send function — builds MIME message and calls Gmail API."""
    try:
        service = _get_gmail_service()

        msg = MIMEMultipart("mixed")
        msg["From"]    = SENDER_EMAIL
        msg["To"]      = to
        msg["Subject"] = subject

        msg.attach(MIMEText(html_body, "html"))

        if attachment_path and Path(attachment_path).exists():
            with open(attachment_path, "rb") as f:
                part = MIMEApplication(f.read(), _subtype="pdf")
                part.add_header(
                    "Content-Disposition",
                    "attachment",
                    filename=Path(attachment_path).name,
                )
                msg.attach(part)

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        service.users().messages().send(userId="me", body={"raw": raw}).execute()
        return {"success": True, "to": to, "subject": subject}

    except HttpError as e:
        return {"success": False, "error": str(e)}
    except FileNotFoundError as e:
        return {"success": False, "error": str(e)}


# ── Email templates ────────────────────────────────────────────────────────

def _base_template(title: str, body_html: str) -> str:
    return f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; color: #1a1a2e;">
      <div style="background: #1D9E75; padding: 24px 32px; border-radius: 8px 8px 0 0;">
        <h1 style="margin:0; color: white; font-size: 22px;">{COMPANY_NAME}</h1>
        <p style="margin:4px 0 0; color: #c8f0e3; font-size: 13px;">HR Onboarding</p>
      </div>
      <div style="padding: 32px; background: #ffffff; border: 1px solid #e0e0e0; border-top: none; border-radius: 0 0 8px 8px;">
        <h2 style="color: #1D9E75; margin-top:0;">{title}</h2>
        {body_html}
        <hr style="border:none; border-top: 1px solid #eeeeee; margin: 24px 0;">
        <p style="font-size: 12px; color: #999999;">
          This is an automated email from {COMPANY_NAME} HR. 
          Please do not reply directly to this email. 
          Contact us at hr@localstreet.in for any queries.
        </p>
      </div>
    </div>
    """


def send_documents_reminder(to: str, name: str, missing_items: list[str]):
    """Remind candidate about missing documents."""
    items_html = "".join(f"<li style='margin:6px 0;'>{item}</li>" for item in missing_items)
    body = f"""
    <p>Dear <strong>{name}</strong>,</p>
    <p>Thank you for your interest in joining <strong>{COMPANY_NAME}</strong>. 
    We noticed the following documents are still pending:</p>
    <ul style="background:#fff8e1; border-left: 4px solid #EF9F27; padding: 12px 24px; border-radius: 4px;">
      {items_html}
    </ul>
    <p>Please submit these at your earliest convenience to proceed with your offer letter.</p>
    <p>Best regards,<br><strong>{COMPANY_NAME} HR Team</strong></p>
    """
    return _send_email(to, f"[{COMPANY_NAME}] Action Required: Pending Documents", _base_template("Documents Pending", body))


def send_offer_letter_email(to: str, name: str, role: str, joining_date: str, pdf_path: str):
    """Send offer letter with PDF attachment."""
    body = f"""
    <p>Dear <strong>{name}</strong>,</p>
    <p>We are delighted to offer you the position of <strong>{role}</strong> at <strong>{COMPANY_NAME}</strong>.</p>
    <div style="background:#e1f5ee; border-left: 4px solid #1D9E75; padding: 16px 20px; border-radius: 4px; margin: 16px 0;">
      <p style="margin:0;"><strong>Your offer letter is attached</strong> to this email as a PDF.</p>
      <p style="margin:8px 0 0;">Expected joining date: <strong>{joining_date}</strong></p>
    </div>
    <p>Please review the offer letter carefully and confirm your acceptance by replying to 
    <a href="mailto:hr@localstreet.in">hr@localstreet.in</a> within <strong>5 working days</strong>.</p>
    <p>We look forward to welcoming you to the team!</p>
    <p>Best regards,<br><strong>{COMPANY_NAME} HR Team</strong></p>
    """
    return _send_email(
        to,
        f"[{COMPANY_NAME}] Offer Letter — {role}",
        _base_template("Your Offer Letter", body),
        attachment_path=pdf_path,
    )


def send_offer_accepted_email(to: str, name: str, joining_date: str, meet_link: str = None):
    """Confirm offer acceptance and share Day 1 details."""
    meet_section = ""
    if meet_link:
        meet_section = f"""
        <div style="background:#e6f1fb; border-left: 4px solid #378ADD; padding: 16px 20px; border-radius: 4px; margin: 16px 0;">
          <strong>Your Day 1 HR Meet link:</strong><br>
          <a href="{meet_link}" style="color:#185FA5;">{meet_link}</a>
        </div>
        """
    body = f"""
    <p>Dear <strong>{name}</strong>,</p>
    <p>We have received your offer acceptance — welcome to <strong>{COMPANY_NAME}</strong>! 🎉</p>
    {meet_section}
    <p><strong>Your joining date:</strong> {joining_date}</p>
    <p><strong>What to expect on Day 1:</strong></p>
    <ul>
      <li>HR orientation on Google Meet — leave policy, company policies, meet your reporting manager</li>
      <li>Training session with your team via Google Meet</li>
      <li>Introduction to related departments</li>
      <li>Daily work sheet setup (mandatory for salary processing)</li>
    </ul>
    <p>Please keep your PAN Card and Aadhaar ready if physical verification is required.</p>
    <p>Best regards,<br><strong>{COMPANY_NAME} HR Team</strong></p>
    """
    return _send_email(
        to,
        f"[{COMPANY_NAME}] Welcome! Day 1 Details Inside",
        _base_template("Offer Accepted — Welcome Aboard!", body),
    )


def send_day_one_reminder(to: str, name: str, hr_meet_link: str, training_meet_link: str, joining_date: str):
    """Send Day 1 schedule with both Google Meet links."""
    body = f"""
    <p>Dear <strong>{name}</strong>,</p>
    <p>Your joining date is <strong>{joining_date}</strong>. Here is your Day 1 schedule:</p>

    <table style="width:100%; border-collapse: collapse; margin: 16px 0;">
      <tr style="background:#f0faf6;">
        <td style="padding:12px; border: 1px solid #ddd; font-weight:bold; width:30%;">Session</td>
        <td style="padding:12px; border: 1px solid #ddd; font-weight:bold;">Google Meet Link</td>
      </tr>
      <tr>
        <td style="padding:12px; border: 1px solid #ddd;">HR Orientation</td>
        <td style="padding:12px; border: 1px solid #ddd;"><a href="{hr_meet_link}">{hr_meet_link}</a></td>
      </tr>
      <tr style="background:#fafafa;">
        <td style="padding:12px; border: 1px solid #ddd;">Team Training</td>
        <td style="padding:12px; border: 1px solid #ddd;"><a href="{training_meet_link}">{training_meet_link}</a></td>
      </tr>
    </table>

    <p>Please join on time. Keep a stable internet connection ready.</p>
    <p>Best regards,<br><strong>{COMPANY_NAME} HR Team</strong></p>
    """
    return _send_email(
        to,
        f"[{COMPANY_NAME}] Day 1 Schedule & Google Meet Links",
        _base_template("Your Day 1 Schedule", body),
    )


def send_onboarding_complete(to: str, name: str):
    """Notify candidate that onboarding is fully complete."""
    body = f"""
    <p>Dear <strong>{name}</strong>,</p>
    <p>Congratulations! Your onboarding at <strong>{COMPANY_NAME}</strong> is now fully complete.</p>
    <div style="background:#e1f5ee; border-left: 4px solid #1D9E75; padding: 16px 20px; border-radius: 4px;">
      <strong>You are all set:</strong>
      <ul style="margin:8px 0 0;">
        <li>Documents submitted and verified</li>
        <li>Offer accepted</li>
        <li>Day 1 orientation completed</li>
        <li>Daily sheet and attendance set up</li>
      </ul>
    </div>
    <p style="margin-top:16px;">Remember to fill your <strong>daily sheet</strong> every working day — 
    it is mandatory and directly linked to salary processing.</p>
    <p>Best regards,<br><strong>{COMPANY_NAME} HR Team</strong></p>
    """
    return _send_email(
        to,
        f"[{COMPANY_NAME}] Onboarding Complete — You're All Set!",
        _base_template("Onboarding Complete!", body),
    )