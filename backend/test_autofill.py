import asyncio
import uuid
from datetime import datetime
from sqlmodel import select
from app.database import async_session
from app.models.user import User, UserRole, OnboardingStage
from app.models.document import Document
from app.models.admission_application import AdmissionApplication
from app.services.admission.admission_assistant_service import auto_fill_from_documents, get_or_create_application

async def run_test():
    async with async_session() as session:
        # 1. Fetch or create a test user
        result = await session.execute(select(User).where(User.email == "test_autofill@saarthi.dev"))
        user = result.scalar_one_or_none()
        if not user:
            user = User(
                email="test_autofill@saarthi.dev",
                full_name="Rahul Sharma",
                google_id="test-autofill-account",
                role=UserRole.STUDENT,
                stage=OnboardingStage.PRE_ADMISSION,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            print(f"Created test user: {user.email}")
        else:
            print(f"Using existing test user: {user.email}")

        # 2. Reset the admission application for this user
        result_app = await session.execute(select(AdmissionApplication).where(AdmissionApplication.user_id == user.id))
        app = result_app.scalar_one_or_none()
        if app:
            await session.delete(app)
            await session.commit()
            print("Deleted old application draft to start fresh")

        # 3. Create fresh application draft
        app = await get_or_create_application(session, user)
        # Clear fields that are seeded from profile
        app.full_name = None
        app.email = None
        app.phone = None
        app.country = None
        session.add(app)
        await session.commit()

        # 4. Clean up any old test documents
        result_docs = await session.execute(select(Document).where(Document.user_id == user.id))
        for old_doc in result_docs.scalars().all():
            await session.delete(old_doc)
        await session.commit()

        # 5. Insert mock Aadhaar doc with simulated OCR text
        aadhaar_text = """
        GOVERNMENT OF INDIA
        Rahul Sharma
        DOB: 15-08-2005
        Male
        Address:
        S/O Manoj Sharma, House No 123, Street 5,
        Sector 15, Chandigarh, 160015
        1234 5678 9012
        """
        aadhaar_doc = Document(
            id=uuid.uuid4(),
            user_id=user.id,
            filename="aadhaar.jpg",
            original_filename="aadhaar.jpg",
            file_path="uploads/aadhaar.jpg",
            file_type="image/jpeg",
            file_size_bytes=10240,
            document_type="aadhaar",
            document_type_display="Aadhaar Card",
            status="uploaded",
            ocr_text=aadhaar_text,
            ocr_confidence=0.95
        )
        session.add(aadhaar_doc)

        # 6. Insert mock SSC Leaving Certificate
        ssc_lc_text = """
        ST. XAVIER'S HIGH SCHOOL
        SCHOOL LEAVING CERTIFICATE
        This is to certify that Rahul Sharma
        Seat No. S123456 passed the Secondary School Certificate examination
        in March 2021 from Central Board of Secondary Education (CBSE).
        Nationality: Indian
        Caste/Category: General
        """
        ssc_doc = Document(
            id=uuid.uuid4(),
            user_id=user.id,
            filename="ssc_lc.pdf",
            original_filename="ssc_lc.pdf",
            file_path="uploads/ssc_lc.pdf",
            file_type="application/pdf",
            file_size_bytes=20480,
            document_type="ssc_leaving_certificate",
            document_type_display="SSC School Leaving Certificate",
            status="uploaded",
            ocr_text=ssc_lc_text,
            ocr_confidence=0.92
        )
        session.add(ssc_doc)

        # 7. Insert mock HSC Leaving Certificate
        hsc_lc_text = """
        DAV JUNIOR COLLEGE
        HIGHER SECONDARY LEAVING CERTIFICATE
        Name: Rahul Sharma
        Seat No. H987654
        passed HSC Science stream examination in March 2023.
        Board: Maharashtra State Board
        """
        hsc_doc = Document(
            id=uuid.uuid4(),
            user_id=user.id,
            filename="hsc_lc.pdf",
            original_filename="hsc_lc.pdf",
            file_path="uploads/hsc_lc.pdf",
            file_type="application/pdf",
            file_size_bytes=20480,
            document_type="hsc_leaving_certificate",
            document_type_display="HSC Junior College Leaving Certificate",
            status="uploaded",
            ocr_text=hsc_lc_text,
            ocr_confidence=0.93
        )
        session.add(hsc_doc)

        await session.commit()
        print("Mock documents uploaded & committed successfully.")

        # Print extracted dicts for debugging
        from app.services.extraction.document_extractor import document_extractor
        for doc in [aadhaar_doc, ssc_doc, hsc_doc]:
            ext = document_extractor.extract(doc.document_type, doc.ocr_text)
            print(f"Extracted for {doc.document_type}: {ext}")

        # 8. Run auto-fill service
        print("Running auto_fill_from_documents...")
        result_fill = await auto_fill_from_documents(session, user)

        print("\n=== AUTO-FILL RESULT ===")
        print(f"Auto-filled Fields: {result_fill['auto_filled_fields']}")
        print(f"Still Missing Fields: {result_fill['still_missing_fields']}")
        print(f"Documents Used: {[d['document_type'] for d in result_fill['documents_used']]}")
        
        print("\n=== RE-LOADED APPLICATION ===")
        fresh_app_res = await session.execute(select(AdmissionApplication).where(AdmissionApplication.user_id == user.id))
        fresh_app = fresh_app_res.scalar_one()
        
        # Validate critical fields
        fields_to_check = [
            "full_name", "date_of_birth", "gender", "address_line1", "city", "state", "postal_code",
            "aadhaar_masked", "previous_institution", "board_10", "passing_year_10", "seat_no_10",
            "nationality", "category", "board_12", "passing_year_12", "seat_no_12", "stream", "country"
        ]
        
        all_passed = True
        for field in fields_to_check:
            val = getattr(fresh_app, field)
            print(f"  {field}: {val}")
            if val is None:
                print(f"  [ERROR] {field} was NOT filled!")
                all_passed = False
                
        if all_passed:
            print("\n[SUCCESS] All expected fields successfully extracted and auto-filled!")
        else:
            print("\n[FAILURE] Some fields failed to auto-fill.")

if __name__ == "__main__":
    asyncio.run(run_test())
