"""TDD regression suite for W6-09: Known OCR defects.

Defects tested:
  1. C-F24: Leaving-certificate `reasonForLeaving` extraction (numbered item + flat text fallback).
  2. C-F25: Aadhaar address parsing robustness (trailing DIST, pincode anywhere, state ordering).
  3. C-F26: SSC/HSC subject table headers without literal 'SUBJECT CODE' (e.g. 'SUBJECT', 'NAME OF SUBJECT').
  4. C-F27: Tier-0 ruled table-to-subject mapping (find_tables -> subjects[]).
"""

import os
import tempfile
import fitz

from app.services.ocr import paddle_regex_extractor as pre
from app.services.ocr import pdf_text_layer
from app.services.ocr.ocr_service import OCRService
from app.services.extraction.extraction_pipeline import ExtractionPipeline


# ─── 1. C-F24: LC reason for leaving ─────────────────────────────────────────


def test_lc_reason_for_leaving_numbered_item():
    """Item 16 with 'Reason of leaving' or 'Reason for leaving' should be extracted."""
    lines = [
        {"x": 100, "y": 100, "w": 200, "h": 20, "text": "1) Name of pupil in full: RENUKE SHUBHAM NITIN", "conf": 0.95},
        {"x": 100, "y": 140, "w": 200, "h": 20, "text": "2) Mother name: RENUKE SUNITA", "conf": 0.95},
        {"x": 100, "y": 180, "w": 200, "h": 20, "text": "9) Date of birth: 15/06/2004", "conf": 0.95},
        {"x": 100, "y": 220, "w": 200, "h": 20, "text": "14) Date of leaving school: 31/05/2020", "conf": 0.95},
        {"x": 100, "y": 260, "w": 200, "h": 20, "text": "16) Reason for leaving school: Passed SSC Examination", "conf": 0.95},
        {"x": 850, "y": 260, "w": 200, "h": 20, "text": "Passed SSC Examination", "conf": 0.95},
    ]
    res = pre.extract_lc(lines)
    assert res.get("leaving", {}).get("reason") == "Passed SSC Examination"


def test_lc_reason_for_leaving_flat_text_fallback():
    """Flat/merged OCR without clean '16)' item grouping should extract reason in fallback."""
    lines = [
        {"x": 100, "y": 100, "w": 400, "h": 20, "text": "MAHARASHTRA STATE BOARD", "conf": 0.95},
        {"x": 100, "y": 130, "w": 400, "h": 20, "text": "SCHOOL LEAVING CERTIFICATE", "conf": 0.95},
        {"x": 100, "y": 160, "w": 400, "h": 20, "text": "Name of the pupil in full : Renuke Shubham Nitin (", "conf": 0.95},
        {"x": 100, "y": 190, "w": 400, "h": 20, "text": "Date of Birth : 15/06/2004", "conf": 0.95},
        {"x": 100, "y": 220, "w": 400, "h": 20, "text": "Date of leaving school : 12/06/2022", "conf": 0.95},
        {"x": 100, "y": 250, "w": 400, "h": 20, "text": "Reason for leaving school : For Higher Education", "conf": 0.95},
        {"x": 100, "y": 280, "w": 400, "h": 20, "text": "Remarks : Good Conduct", "conf": 0.95},
    ]
    res = pre.extract_lc(lines)
    assert res.get("leaving", {}).get("reason") == "For Higher Education"

    # Verify schema mapping transforms leaving.reason into schema camelCase reasonForLeaving
    pipeline = ExtractionPipeline()
    schema_mapped = pipeline._flat_to_nested(res, "ssc_leaving_certificate")
    assert schema_mapped.get("reasonForLeaving") == "For Higher Education"


def test_lc_reason_for_leaving_noisy_labels():
    """Various label variations like 'Reason of leaving', 'Reason for TC' should match."""
    lines = [
        {"x": 100, "y": 100, "w": 400, "h": 20, "text": "TRANSFER CERTIFICATE", "conf": 0.95},
        {"x": 100, "y": 130, "w": 400, "h": 20, "text": "Name of the pupil in full: Patel Aakash R.", "conf": 0.95},
        {"x": 100, "y": 160, "w": 400, "h": 20, "text": "Date of birth: 10/10/2003", "conf": 0.95},
        {"x": 100, "y": 190, "w": 400, "h": 20, "text": "16. Reason of leaving the institution - Completed 12th Std", "conf": 0.95},
    ]
    res = pre.extract_lc(lines)
    assert "Completed 12th Std" in res.get("leaving", {}).get("reason", "")


# ─── 2. C-F25: Aadhaar address parsing ──────────────────────────────────────


def test_aadhaar_address_parsing_trailing_dist():
    """Address with DIST trailing after pincode."""
    addr = "S/O: Ramesh Nitin Renuke, Flat No 204, Galaxy Apts, Kothrud, Pune, Maharashtra 411038, DIST: Pune"
    comp = pre.parse_aadhaar_address(addr)
    assert comp.get("pincode") == "411038"
    assert comp.get("state") == "Maharashtra"
    assert comp.get("district") == "Pune"
    assert "Ramesh Nitin Renuke" in comp.get("relation", "")


def test_aadhaar_address_parsing_pincode_in_middle():
    """Pincode placed in the middle of address tokens."""
    addr = "H.No 12, Rampur Village, PIN - 411001, Pune District, Maharashtra"
    comp = pre.parse_aadhaar_address(addr)
    assert comp.get("pincode") == "411001"
    assert comp.get("state") == "Maharashtra"
    assert "Pune" in comp.get("district", "")


def test_aadhaar_address_parsing_explicit_district_no_state():
    """Explicit DIST: label should be parsed even if state is absent."""
    addr = "Near Maruti Mandir, At Post Sinnar, DISTT: Nashik 422103"
    comp = pre.parse_aadhaar_address(addr)
    assert comp.get("pincode") == "422103"
    assert comp.get("district") == "Nashik"


def test_aadhaar_address_parsing_district_before_state():
    """Standard Indian address order: Village, Dist Pune, Maharashtra - 411001."""
    addr = "Room 5, Gandhi Chowk, Baramati, Dist. Pune, Maharashtra - 413102"
    comp = pre.parse_aadhaar_address(addr)
    assert comp.get("pincode") == "413102"
    assert comp.get("state") == "Maharashtra"
    assert comp.get("district") == "Pune"


# ─── 3. C-F26: SSC / HSC subject table header flexibility ───────────────────


def test_ssc_subject_extraction_with_plain_subject_header():
    """extract_ssc should parse subjects when header is 'SUBJECT' instead of 'SUBJECT CODE'."""
    lines = [
        {"x": 50, "y": 80, "w": 400, "h": 20, "text": "MAHARASHTRA STATE BOARD OF SECONDARY EDUCATION", "conf": 0.95},
        {"x": 50, "y": 100, "w": 300, "h": 20, "text": "STATEMENT OF MARKS", "conf": 0.95},
        {"x": 50, "y": 120, "w": 200, "h": 20, "text": "SEAT No. : A123456", "conf": 0.95},
        {"x": 50, "y": 140, "w": 300, "h": 20, "text": "CANDIDATE NAME : RENUKE SHUBHAM NITIN", "conf": 0.95},
        # Table header without literal "CODE"
        {"x": 50, "y": 200, "w": 100, "h": 20, "text": "SUBJECT", "conf": 0.95},
        {"x": 200, "y": 200, "w": 80, "h": 20, "text": "MAX MARKS", "conf": 0.95},
        {"x": 350, "y": 200, "w": 80, "h": 20, "text": "MARKS OBTAINED", "conf": 0.95},
        {"x": 500, "y": 200, "w": 50, "h": 20, "text": "GRADE", "conf": 0.95},
        # Subject rows
        {"x": 50, "y": 230, "w": 100, "h": 20, "text": "ENGLISH", "conf": 0.95},
        {"x": 200, "y": 230, "w": 80, "h": 20, "text": "100", "conf": 0.95},
        {"x": 350, "y": 230, "w": 80, "h": 20, "text": "78", "conf": 0.95},
        {"x": 500, "y": 230, "w": 50, "h": 20, "text": "A", "conf": 0.95},
        {"x": 50, "y": 260, "w": 100, "h": 20, "text": "MATHEMATICS", "conf": 0.95},
        {"x": 200, "y": 260, "w": 80, "h": 20, "text": "100", "conf": 0.95},
        {"x": 350, "y": 260, "w": 80, "h": 20, "text": "92", "conf": 0.95},
        {"x": 500, "y": 260, "w": 50, "h": 20, "text": "A+", "conf": 0.95},
        {"x": 50, "y": 290, "w": 100, "h": 20, "text": "SCIENCE", "conf": 0.95},
        {"x": 200, "y": 290, "w": 80, "h": 20, "text": "100", "conf": 0.95},
        {"x": 350, "y": 290, "w": 80, "h": 20, "text": "85", "conf": 0.95},
        {"x": 50, "y": 330, "w": 200, "h": 20, "text": "TOTAL MARKS : 255", "conf": 0.95},
        {"x": 50, "y": 350, "w": 200, "h": 20, "text": "PERCENTAGE : 85.00%", "conf": 0.95},
        {"x": 50, "y": 370, "w": 100, "h": 20, "text": "RESULT : PASS", "conf": 0.95},
    ]
    res = pre.extract_ssc(lines)
    subjects = res.get("subjects", [])
    assert len(subjects) == 3, f"Expected 3 subjects but got {len(subjects)}: {subjects}"
    assert subjects[0]["subject_name"] == "ENGLISH"
    assert subjects[0]["marks_obtained"] == 78
    assert subjects[1]["subject_name"] == "MATHEMATICS"
    assert subjects[1]["marks_obtained"] == 92


def test_hsc_subject_extraction_with_name_of_subject_header():
    """extract_hsc should parse subjects when header is 'NAME OF SUBJECT'."""
    lines = [
        {"x": 50, "y": 80, "w": 400, "h": 20, "text": "MAHARASHTRA STATE BOARD HIGHER SECONDARY", "conf": 0.95},
        {"x": 50, "y": 100, "w": 300, "h": 20, "text": "STATEMENT OF MARKS", "conf": 0.95},
        {"x": 50, "y": 120, "w": 200, "h": 20, "text": "SEAT No. : M123456", "conf": 0.95},
        {"x": 50, "y": 140, "w": 300, "h": 20, "text": "CANDIDATE NAME : PATEL AAKASH", "conf": 0.95},
        {"x": 50, "y": 200, "w": 150, "h": 20, "text": "NAME OF SUBJECT", "conf": 0.95},
        {"x": 250, "y": 200, "w": 80, "h": 20, "text": "MAX MARKS", "conf": 0.95},
        {"x": 380, "y": 200, "w": 80, "h": 20, "text": "MARKS OBTAINED", "conf": 0.95},
        {"x": 50, "y": 230, "w": 150, "h": 20, "text": "PHYSICS", "conf": 0.95},
        {"x": 250, "y": 230, "w": 80, "h": 20, "text": "100", "conf": 0.95},
        {"x": 380, "y": 230, "w": 80, "h": 20, "text": "88", "conf": 0.95},
        {"x": 50, "y": 260, "w": 150, "h": 20, "text": "CHEMISTRY", "conf": 0.95},
        {"x": 250, "y": 260, "w": 80, "h": 20, "text": "100", "conf": 0.95},
        {"x": 380, "y": 260, "w": 80, "h": 20, "text": "91", "conf": 0.95},
        {"x": 50, "y": 320, "w": 200, "h": 20, "text": "TOTAL MARKS : 179", "conf": 0.95},
        {"x": 50, "y": 340, "w": 100, "h": 20, "text": "RESULT : PASS", "conf": 0.95},
    ]
    res = pre.extract_hsc(lines)
    subjects = res.get("subjects", [])
    assert len(subjects) == 2, f"Expected 2 subjects but got {len(subjects)}: {subjects}"
    assert subjects[0]["subject_name"] == "PHYSICS"
    assert subjects[0]["marks_obtained"] == 88


# ─── 4. C-F27: Tier-0 ruled table-to-subject mapping ────────────────────────


def test_table_to_subjects_parser():
    """pdf_text_layer.table_to_subjects should extract structured subject dicts from 2D tables."""
    raw_table = [
        ["SUB CODE", "SUBJECT NAME", "MAX MARKS", "MARKS OBTAINED", "GRADE"],
        ["01", "ENGLISH", "100", "078", "A"],
        ["02", "MATHEMATICS", "100", "094", "A+"],
        ["03", "SCIENCE & TECH", "100", "086", "A"],
        ["04", "SOCIAL SCIENCES", "100", "072", "B+"],
        ["", "TOTAL", "400", "330", ""],
    ]
    subjects = pdf_text_layer.table_to_subjects([raw_table])
    assert len(subjects) == 4
    assert subjects[0] == {
        "subject_name": "ENGLISH",
        "maximum_marks": 100,
        "marks_obtained": 78,
        "grade": "A",
    }
    assert subjects[1]["subject_name"] == "MATHEMATICS"
    assert subjects[1]["marks_obtained"] == 94
    assert subjects[2]["subject_name"] == "SCIENCE & TECH"
    assert subjects[3]["subject_name"] == "SOCIAL SCIENCES"


def test_tier0_process_document_digital_with_table():
    """process_document_digital should populate subjects[] from PyMuPDF tables when digital."""
    with tempfile.TemporaryDirectory() as tmpdir:
        pdf_path = os.path.join(tmpdir, "digital_marksheet.pdf")
        doc = fitz.open()
        page = doc.new_page(width=595, height=842)
        page.insert_text((50, 60), "MAHARASHTRA STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION", fontsize=9)
        page.insert_text((50, 80), "SECONDARY SCHOOL CERTIFICATE EXAMINATION", fontsize=9)
        page.insert_text((50, 95), "STATEMENT OF MARKS", fontsize=10)
        page.insert_text((50, 120), "SEAT No. : A123456", fontsize=9)
        page.insert_text((50, 135), "CANDIDATE NAME : RENUKE SHUBHAM NITIN", fontsize=9)
        page.insert_text((50, 150), "MOTHER NAME : RENUKE SUNITA", fontsize=9)

        rows = [
            ("SUBJECT", "MAX MARKS", "MARKS OBTAINED", "GRADE"),
            ("ENGLISH", "100", "78", "A"),
            ("MATHEMATICS", "100", "92", "A+"),
            ("SCIENCE", "100", "85", "A"),
            ("SOCIAL SCIENCE", "100", "74", "B+"),
        ]
        x0, y0, col_w, row_h = 50, 170, 125, 22
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                rect = fitz.Rect(
                    x0 + c * col_w, y0 + r * row_h, x0 + (c + 1) * col_w, y0 + (r + 1) * row_h
                )
                page.draw_rect(rect, color=(0, 0, 0), width=0.7)
                page.insert_text((rect.x0 + 4, rect.y1 - 7), cell, fontsize=8)

        page.insert_text((50, 330), "TOTAL MARKS : 329", fontsize=9)
        page.insert_text((50, 345), "PERCENTAGE : 82.25", fontsize=9)
        page.insert_text((50, 360), "RESULT : PASS", fontsize=9)

        doc.save(pdf_path)
        doc.close()

        ocr_svc = OCRService()
        result = ocr_svc.process_document_digital(pdf_path)
        assert result is not None
        assert result["document_type"] == "ssc"
        extracted = result["extracted_fields"]
        subjects = extracted.get("subjects", [])
        assert len(subjects) == 4
        assert subjects[0]["subject_name"] == "ENGLISH"
        assert subjects[0]["marks_obtained"] == 78
        assert extracted.get("passed_all_subjects") is True
