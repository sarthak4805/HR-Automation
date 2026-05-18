"""
Offer Letter PDF Generator
Uses ReportLab to create a professional offer letter PDF.
"""

import os
from datetime import date
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY

OUTPUT_DIR = "offer_letters"
os.makedirs(OUTPUT_DIR, exist_ok=True)

COMPANY_NAME    = "LocalStreet"
COMPANY_ADDRESS = "Mumbai, Maharashtra, India"
COMPANY_EMAIL   = "hr@localstreet.in"
COMPANY_PHONE   = "+91-XXXXXXXXXX"
BRAND_COLOR     = colors.HexColor("#1D9E75")
DARK_COLOR      = colors.HexColor("#1a1a2e")


def generate_offer_letter(
    candidate_id: str,
    full_name: str,
    email: str,
    role: str,
    role_type: str,
    joining_date: str,
    ctc: str = "As discussed",
) -> str:
    """
    Generate a PDF offer letter and return its file path.
    """
    filename = f"{OUTPUT_DIR}/offer_letter_{candidate_id}.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=A4,
        rightMargin=2.5 * cm,
        leftMargin=2.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()
    story  = []

    # ── Header ──────────────────────────────────────────────────────────────
    header_style = ParagraphStyle(
        "Header",
        parent=styles["Normal"],
        fontSize=22,
        textColor=BRAND_COLOR,
        fontName="Helvetica-Bold",
        alignment=TA_LEFT,
    )
    sub_style = ParagraphStyle(
        "Sub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#666666"),
        alignment=TA_LEFT,
    )

    story.append(Paragraph(COMPANY_NAME, header_style))
    story.append(Paragraph(f"{COMPANY_ADDRESS} &nbsp;|&nbsp; {COMPANY_EMAIL} &nbsp;|&nbsp; {COMPANY_PHONE}", sub_style))
    story.append(Spacer(1, 0.3 * cm))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_COLOR))
    story.append(Spacer(1, 0.5 * cm))

    # ── Date & ref ───────────────────────────────────────────────────────────
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#444444"))
    story.append(Paragraph(f"Date: {date.today().strftime('%d %B %Y')}", meta_style))
    story.append(Paragraph(f"Ref: {COMPANY_NAME.upper()}/OL/{candidate_id}", meta_style))
    story.append(Spacer(1, 0.6 * cm))

    # ── Title ────────────────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "Title",
        parent=styles["Normal"],
        fontSize=15,
        fontName="Helvetica-Bold",
        textColor=DARK_COLOR,
        alignment=TA_CENTER,
        spaceAfter=6,
    )
    story.append(Paragraph("OFFER OF EMPLOYMENT", title_style))
    story.append(HRFlowable(width="50%", thickness=0.5, color=colors.HexColor("#cccccc"), hAlign="CENTER"))
    story.append(Spacer(1, 0.6 * cm))

    # ── Salutation ───────────────────────────────────────────────────────────
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=11,
        leading=18,
        alignment=TA_JUSTIFY,
        textColor=DARK_COLOR,
    )
    story.append(Paragraph(f"Dear <b>{full_name}</b>,", body_style))
    story.append(Spacer(1, 0.3 * cm))
    story.append(Paragraph(
        f"We are pleased to extend this offer of employment to you at <b>{COMPANY_NAME}</b>. "
        f"After a thorough review of your qualifications and interview process, we are confident "
        f"that you will be a valuable addition to our team.",
        body_style,
    ))
    story.append(Spacer(1, 0.5 * cm))

    # ── Details table ────────────────────────────────────────────────────────
    table_label = ParagraphStyle("TL", parent=styles["Normal"], fontSize=13, fontName="Helvetica-Bold", textColor=DARK_COLOR)
    story.append(Paragraph("Employment Details", table_label))
    story.append(Spacer(1, 0.25 * cm))

    role_label = "Field Role" if role_type == "field" else "Office Role"
    data = [
        ["Position",      role],
        ["Role Type",     role_label],
        ["Joining Date",  joining_date],
        ["CTC",           ctc],
        ["Work Location", COMPANY_ADDRESS],
        ["Reporting To",  "Your Reporting Manager (to be shared on Day 1)"],
    ]

    tbl = Table(data, colWidths=[5 * cm, 11 * cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (0, -1), colors.HexColor("#f0faf6")),
        ("TEXTCOLOR",   (0, 0), (0, -1), colors.HexColor("#0F6E56")),
        ("FONTNAME",    (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 10),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#fafafa")]),
        ("GRID",        (0, 0), (-1, -1), 0.4, colors.HexColor("#dddddd")),
        ("TOPPADDING",  (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("VALIGN",      (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.6 * cm))

    # ── Day 1 info ───────────────────────────────────────────────────────────
    story.append(Paragraph("What to Expect on Day 1", table_label))
    story.append(Spacer(1, 0.2 * cm))

    day1_items = [
        "HR orientation on Google Meet — introduction to your reporting manager, leave policy, and company policies.",
        "Training session by the concerned team via Google Meet.",
        "Introduction to related departments and sharing of team contact numbers.",
        "Daily work sheet setup — mandatory for salary processing.",
    ]
    if role_type == "field":
        day1_items.append("You will be added to a WhatsApp group for sign-in and sign-out attendance selfies.")

    bullet_style = ParagraphStyle("Bullet", parent=body_style, fontSize=10, leftIndent=15, spaceAfter=4)
    for item in day1_items:
        story.append(Paragraph(f"• &nbsp; {item}", bullet_style))
    story.append(Spacer(1, 0.5 * cm))

    # ── Acceptance clause ────────────────────────────────────────────────────
    story.append(Paragraph(
        "Please confirm your acceptance of this offer by replying to this email or signing below. "
        "This offer is valid for <b>5 working days</b> from the date of this letter.",
        body_style,
    ))
    story.append(Spacer(1, 0.8 * cm))

    # ── Signature block ──────────────────────────────────────────────────────
    sig_data = [
        ["Authorised Signatory", "", "Candidate Acceptance"],
        [f"{COMPANY_NAME} HR Team", "", full_name],
        [date.today().strftime("%d %B %Y"), "", "Date: _______________"],
    ]
    sig_tbl = Table(sig_data, colWidths=[7 * cm, 2 * cm, 7 * cm])
    sig_tbl.setStyle(TableStyle([
        ("FONTSIZE",   (0, 0), (-1, -1), 10),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("LINEABOVE",  (0, 0), (0, 0), 0.5, colors.HexColor("#aaaaaa")),
        ("LINEABOVE",  (2, 0), (2, 0), 0.5, colors.HexColor("#aaaaaa")),
        ("TEXTCOLOR",  (0, 0), (-1, -1), DARK_COLOR),
    ]))
    story.append(sig_tbl)
    story.append(Spacer(1, 0.5 * cm))

    # ── Footer ───────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc")))
    footer_style = ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#999999"), alignment=TA_CENTER)
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(
        f"This is a confidential document issued by {COMPANY_NAME}. "
        "Unauthorized sharing or reproduction is prohibited.",
        footer_style,
    ))

    doc.build(story)
    return filename