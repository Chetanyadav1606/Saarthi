"""
Receipt PDF generation using reportlab. Generates a single-page receipt per payment.
"""

import io
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
)

from app.services.fees.fee_catalog import get_fee_label


def _fmt_inr(paise: int) -> str:
    """Format paise as an INR string like ₹1,21,000.00"""
    value = paise / 100.0
    return f"₹{value:,.2f}"


def build_receipt_pdf(
    receipt_number: str,
    paid_at: str,
    student_name: str,
    admission_id: Optional[str],
    fee_type: str,
    semester: Optional[str],
    amount: int,
) -> bytes:
    """Build a receipt PDF as bytes."""
    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        title=f"Receipt {receipt_number}",
        author="Saarthi College",
    )

    center = ParagraphStyle("center", alignment=TA_CENTER, fontName="Helvetica-Bold", fontSize=16, leading=20)
    center_small = ParagraphStyle("center_small", alignment=TA_CENTER, fontName="Helvetica", fontSize=10, leading=14)
    title = ParagraphStyle("title", alignment=TA_CENTER, fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=colors.HexColor("#1f3a5f"))
    label = ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=colors.grey)
    value = ParagraphStyle("value", fontName="Helvetica", fontSize=10, leading=13)
    bold = ParagraphStyle("bold", fontName="Helvetica-Bold", fontSize=10, leading=13)
    footer = ParagraphStyle("footer", alignment=TA_CENTER, fontName="Helvetica-Oblique", fontSize=8, leading=11, textColor=colors.grey)

    fee_label = get_fee_label(fee_type)
    if semester:
        fee_desc = f"{fee_label} (Semester {semester})"
    else:
        fee_desc = fee_label

    elements = []
    elements.append(Paragraph("SAARTHI COLLEGE OF ENGINEERING & TECHNOLOGY", center))
    elements.append(Paragraph("Admission & Accounts Office · saarthi.college", center_small))
    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph("OFFICIAL FEE RECEIPT", title))
    elements.append(Spacer(1, 4 * mm))

    # Header details
    meta = [
        ["Receipt No.", receipt_number],
        ["Payment Date", paid_at],
        ["Student Name", student_name],
        ["Admission ID", admission_id or "—"],
    ]
    meta_table = Table(meta, colWidths=[50 * mm, 105 * mm])
    meta_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(meta_table)
    elements.append(Spacer(1, 5 * mm))

    # Amount table
    rows = [
        [Paragraph("Fee Description", label), Paragraph("Amount", label)],
        [Paragraph(fee_desc, value), Paragraph(_fmt_inr(amount), bold)],
    ]
    amt_table = Table(rows, colWidths=[120 * mm, 35 * mm])
    amt_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9d2dc")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
    ]))
    elements.append(amt_table)
    elements.append(Spacer(1, 5 * mm))

    elements.append(Paragraph("Amount Paid", ParagraphStyle(
        "amtdone", fontName="Helvetica-Bold", fontSize=11, leading=14, alignment=TA_RIGHT,
    )))
    elements.append(Paragraph(_fmt_inr(amount), ParagraphStyle(
        "amtval", fontName="Helvetica-Bold", fontSize=15, leading=18, alignment=TA_RIGHT,
        textColor=colors.HexColor("#1f3a5f"),
    )))
    elements.append(Spacer(1, 12 * mm))

    elements.append(Paragraph("This is a computer-generated receipt issued by Saarthi College.", footer))
    elements.append(Paragraph("Please retain it for reference and future scholarship applications.", footer))

    doc.build(elements)
    return buf.getvalue()
