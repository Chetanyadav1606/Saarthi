"""
TDD suite validating fee receipt PDF generation, canonical payment PDF endpoint,
query token authentication, profile generation key aliases, and document auto-fill.
"""

import uuid
from datetime import date, datetime
import pytest
import pytest_asyncio
import fitz  # PyMuPDF
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.models.user import User, UserRole, AdmissionStatus
from app.models.payment import FeePayment, PaymentStatus, FeeType
from app.models.document import Document, DocumentStatus
from app.services.auth.auth_service import create_access_token
from app.services.fees.receipt_pdf import build_receipt_pdf
from app.services.fees.fee_catalog import get_fee_label
from app.routers.documents import _get_profile_value
from app.services.admission.admission_assistant_service import (
    _parse_dob,
    apply_profile_to_application,
    auto_fill_from_documents,
)


@pytest.mark.asyncio
async def test_receipt_pdf_renders_rupees_accurately():
    """Verify that build_receipt_pdf treats amount as rupees directly, not paise."""
    pdf_bytes = build_receipt_pdf(
        receipt_number="RCP-2026-TEST01",
        paid_at="25 Oct 2026, 12:00 PM",
        student_name="Aarav Sharma",
        admission_id="ADM-2026-0042",
        fee_type="admission_full",
        semester=None,
        amount=121000,
        department="Computer Engineering",
        quota="Merit",
        order_id="order_test_123",
        payment_id="pay_test_456",
        payment_method="razorpay_gateway",
    )
    assert len(pdf_bytes) > 1000

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page_text = doc[0].get_text()

    # Must contain 121,000.00 and NOT 1,210.00
    assert "121,000.00" in page_text
    assert "1,210.00" not in page_text

    # Must NOT contain Unicode corruption characters (like \uFFFD or lone I)
    assert "\ufffd" not in page_text
    assert "Admission Fee (Full Payment)" in page_text or "Admission Fee" in page_text
    assert "Computer Engineering" in page_text
    assert "ADM-2026-0042" in page_text


def test_fee_catalog_labels_format_cleanly():
    """Verify fee labels do not contain raw underscores."""
    assert get_fee_label("admission_full") == "Admission Fee (Full Payment)"
    assert get_fee_label("admission_installment_1") == "Admission Fee (Installment 1)"
    assert get_fee_label("admission_installment_2") == "Admission Fee (Installment 2)"
    assert get_fee_label("hostel_fee") == "Hostel Accommodation Fee"


def test_parse_dob_robustness():
    """Verify date of birth parsing handles dot, slash, spaced and hyphen formats without truncation."""
    assert _parse_dob("15/08/2000") == date(2000, 8, 15)
    assert _parse_dob("15.08.2000") == date(2000, 8, 15)
    assert _parse_dob("15 - 08 - 2000") == date(2000, 8, 15)
    assert _parse_dob("2000-08-15") == date(2000, 8, 15)
    assert _parse_dob("15 / 08 / 2000") == date(2000, 8, 15)


def test_get_profile_value_resolves_snake_and_camel_case():
    """Verify _get_profile_value resolves snake_case regex fields and camelCase schema fields."""
    regex_fields = {
        "candidate_name": "Rohan Deshmukh",
        "seat_no": "M876543",
        "exam_year": "2023",
        "total_marks": "450",
        "percentage": "90.0%",
        "dob": "12/04/2005",
        "aadhaar_number": "9876 5432 1098",
        "last_school_attended": "Modern College Pune",
        "mother_name": "Sunita",
        "caste": "OBC",
    }
    assert _get_profile_value(regex_fields, "candidateName") == "Rohan Deshmukh"
    assert _get_profile_value(regex_fields, "seatNumber") == "M876543"
    assert _get_profile_value(regex_fields, "examYear") == "2023"
    assert _get_profile_value(regex_fields, "totalMarks") == "450"
    assert _get_profile_value(regex_fields, "percentage") == "90.0%"
    assert _get_profile_value(regex_fields, "dateOfBirth") == "12/04/2005"
    assert _get_profile_value(regex_fields, "aadhaarNumber") == "9876 5432 1098"
    assert _get_profile_value(regex_fields, "lastSchoolAttended") == "Modern College Pune"
    assert _get_profile_value(regex_fields, "motherName") == "Sunita"
    assert _get_profile_value(regex_fields, "caste") == "OBC"


@pytest_asyncio.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.mark.asyncio
async def test_apply_profile_to_application_populates_address_subfields():
    """Verify apply_profile_to_application maps address line, city, state, and postal code."""
    from app.database import async_session
    from app.services.admission.admission_assistant_service import get_or_create_application

    async with async_session() as session:
        user = User(
            email=f"app_prof_{uuid.uuid4().hex[:6]}@example.com",
            full_name="Profile Student",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.ENROLLED,
            google_id=f"gid_{uuid.uuid4().hex[:10]}",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        profile = {
            "name": "Profile Student",
            "dateOfBirth": "15.08.2003",
            "aadhaarNumber": "1234-5678-9012",
            "address": "Flat 402, Sunshine Heights, Pune, Maharashtra 411001",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "411001",
            "seatNumber": "S12345",
            "examYear": "2021",
            "board": "Maharashtra State Board",
        }

        result = await apply_profile_to_application(session, user, profile)
        assert "address_line1" in result["fields_applied"]
        assert "city" in result["fields_applied"]
        assert "state" in result["fields_applied"]
        assert "postal_code" in result["fields_applied"]

        app_obj = await get_or_create_application(session, user)
        assert app_obj.city == "Pune"
        assert app_obj.state == "Maharashtra"
        assert app_obj.postal_code == "411001"
        assert app_obj.date_of_birth == date(2003, 8, 15)


@pytest.mark.asyncio
async def test_auto_fill_from_documents_prioritizes_extracted_fields():
    """Verify auto_fill_from_documents reads doc.extracted_fields and field aliases."""
    from app.database import async_session
    from app.services.admission.admission_assistant_service import get_or_create_application

    async with async_session() as session:
        user = User(
            email=f"autofill_{uuid.uuid4().hex[:6]}@example.com",
            full_name="Autofill Student",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.ENROLLED,
            google_id=f"gid_{uuid.uuid4().hex[:10]}",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        aadhaar_doc = Document(
            user_id=user.id,
            filename="aadhaar.pdf",
            original_filename="aadhaar.pdf",
            file_path="dummy_path.pdf",
            file_type="application/pdf",
            file_size_bytes=100,
            document_type="aadhaar",
            status=DocumentStatus.VERIFIED,
            extracted_fields={
                "fields": {
                    "candidateName": "Autofill Student",
                    "dob": "20/11/2004",
                    "gender": "Female",
                    "address": "123 Green Avenue, Nagpur, Maharashtra 440001",
                }
            },
        )
        ssc_doc = Document(
            user_id=user.id,
            filename="ssc.pdf",
            original_filename="ssc.pdf",
            file_path="dummy_path2.pdf",
            file_type="application/pdf",
            file_size_bytes=100,
            document_type="ssc_marksheet",
            status=DocumentStatus.VERIFIED,
            extracted_fields={
                "board": "Maharashtra State Board",
                "seat_no": "M998877",
                "percentage": "88.50%",
                "exam_year": "2020",
            },
        )
        session.add(aadhaar_doc)
        session.add(ssc_doc)
        await session.commit()

        res = await auto_fill_from_documents(session, user)
        assert "date_of_birth" in res["auto_filled_fields"] or res["application"]["date_of_birth"] is not None

        app_obj = await get_or_create_application(session, user)
        assert app_obj.full_name == "Autofill Student"
        assert app_obj.gender == "Female"
        assert app_obj.date_of_birth == date(2004, 11, 20)
        assert app_obj.postal_code == "440001"
        assert app_obj.board_10 == "Maharashtra State Board"
        assert app_obj.seat_no_10 == "M998877"
        assert app_obj.percentage_10 == "88.50%"
        assert app_obj.passing_year_10 == "2020"


@pytest.mark.asyncio
async def test_canonical_payment_pdf_endpoint_and_query_token(async_client: AsyncClient):
    """Verify GET /api/v1/payment/receipt/{id}/pdf returns PDF bytes and accepts query token."""
    from app.database import async_session

    async with async_session() as session:
        user = User(
            email=f"pay_pdf_{uuid.uuid4().hex[:6]}@example.com",
            full_name="PDF Audit Student",
            role=UserRole.STUDENT,
            admission_status=AdmissionStatus.ENROLLED,
            department="Mechanical Engineering",
            admission_id="ADM-MECH-99",
            fee_quota="merit",
            google_id=f"gid_{uuid.uuid4().hex[:10]}",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        payment = FeePayment(
            id=uuid.uuid4(),
            user_id=user.id,
            order_id="order_pdf_test",
            payment_id="pay_pdf_test",
            amount=121000,
            amount_in_paise=12100000,
            currency="INR",
            status=PaymentStatus.CAPTURED.value,
            fee_type=FeeType.ADMISSION_FULL.value,
            receipt_number=f"RCP-2026-{uuid.uuid4().hex[:6].upper()}",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(payment)
        await session.commit()
        await session.refresh(payment)

    token = create_access_token(user.id, user.role.value)

    # 1. Bearer Header access to PDF
    res = await async_client.get(
        f"/api/v1/payment/receipt/{payment.id}/pdf",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert "attachment; filename=" in res.headers["content-disposition"]
    assert len(res.content) > 1000

    # 2. Query token access to PDF (simulating browser window.open)
    res_query = await async_client.get(
        f"/api/v1/payment/receipt/{payment.id}/pdf?token={token}",
    )
    assert res_query.status_code == 200
    assert res_query.headers["content-type"] == "application/pdf"

    # 3. Query token access to HTML receipt
    res_html = await async_client.get(
        f"/api/v1/payment/receipt/{payment.id}?token={token}",
    )
    assert res_html.status_code == 200
    assert "Mechanical Engineering" in res_html.text
    assert "ADM-MECH-99" in res_html.text
