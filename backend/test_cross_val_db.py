import asyncio
import sys
import os

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlmodel import select
from app.database import async_session
from app.models.user import User
from app.models.document import Document, DocumentStatus
from app.services.extraction.cross_doc_validator import cross_doc_validator

async def run_db_test():
    print("=" * 80)
    print("RUNNING DATABASE INTEGRATION TEST FOR CROSS-DOCUMENT VALIDATION")
    print("=" * 80)
    
    async with async_session() as session:
        # Get an existing user from the database to avoid NotNullViolation constraints
        stmt = select(User).limit(1)
        res = await session.execute(stmt)
        user = res.scalars().first()
        
        if not user:
            print("No user found in database. Creating a mock user...")
            user = User(
                email="test_cross_val@example.com",
                hashed_password="mock_password",
                full_name="Test User",
                google_id="mock_google_id",
                role="student"
            )
            session.add(user)
            await session.flush()
        else:
            print(f"Using existing database user with ID: {user.id}")
        
        # 2. Insert mock documents with spelling variations (should trigger fuzzy match)
        doc_aadhaar = Document(
            user_id=user.id,
            filename="aadhaar.pdf",
            original_filename="aadhaar.pdf",
            file_path="/mock/aadhaar.pdf",
            file_type="pdf",
            document_type="aadhaar",
            status=DocumentStatus.EXTRACTION_COMPLETED,
            extracted_fields={
                "fields": {
                    "name": "Shubham Nitin Renuke",
                    "dateOfBirth": "2005-05-15"
                }
            }
        )
        
        doc_lc = Document(
            user_id=user.id,
            filename="lc.pdf",
            original_filename="lc.pdf",
            file_path="/mock/lc.pdf",
            file_type="pdf",
            document_type="ssc_leaving_certificate",
            status=DocumentStatus.EXTRACTION_COMPLETED,
            extracted_fields={
                "fields": {
                    "motherName": "Pranita",  # spelling 1
                    "dateOfBirth": "2005-05-15",
                    "studentName": {
                        "firstName": "Shubham",
                        "surname": "Renuke",
                        "middleName": "Nitin"
                    }
                }
            }
        )
        
        doc_marksheet = Document(
            user_id=user.id,
            filename="marksheet.pdf",
            original_filename="marksheet.pdf",
            file_path="/mock/marksheet.pdf",
            file_type="pdf",
            document_type="ssc_marksheet",
            status=DocumentStatus.EXTRACTION_COMPLETED,
            extracted_fields={
                "fields": {
                    "motherName": "Pranit",  # spelling 2 (minor variation)
                    "candidateName": "Renuke Shubham Nitin"
                }
            }
        )
        
        session.add(doc_aadhaar)
        session.add(doc_lc)
        session.add(doc_marksheet)
        await session.flush()
        
        # 3. Run cross validation on the list
        print("Running cross_doc_validator.validate_and_autofill on database records...")
        docs = [doc_aadhaar, doc_lc, doc_marksheet]
        cross_doc_validator.validate_and_autofill(docs)
        
        # Check motherName (fuzzy matched to "Pranita")
        m_lc = doc_lc.extracted_fields["fields"]["motherName"]
        m_ms = doc_marksheet.extracted_fields["fields"]["motherName"]
        
        print("\nChecking motherName (Fuzzy Match):")
        print(f"  LC Mother Name field: {m_lc}")
        print(f"  Marksheet Mother Name field: {m_ms}")
        
        assert m_lc["value"] == "Pranita"
        assert m_lc["confidence"] == 0.7
        assert m_lc["minor_variation"] is True
        
        assert m_ms["value"] == "Pranita"
        assert m_ms["confidence"] == 0.7
        assert m_ms["minor_variation"] is True
        print("  [OK] Mother Name fuzzy verification PASSED!")
        
        # Check dateOfBirth (exact match)
        dob_aadhaar = doc_aadhaar.extracted_fields["fields"]["dateOfBirth"]
        dob_lc = doc_lc.extracted_fields["fields"]["dateOfBirth"]
        
        print("\nChecking dateOfBirth (Exact Match):")
        print(f"  Aadhaar DOB field: {dob_aadhaar}")
        print(f"  LC DOB field: {dob_lc}")
        
        assert dob_aadhaar["value"] == "2005-05-15"
        assert dob_aadhaar["confidence"] == 1.0
        
        assert dob_lc["value"] == "2005-05-15"
        assert dob_lc["confidence"] == 1.0
        print("  [OK] DOB exact verification PASSED!")
        
        # 4. Introduce a hard conflict in candidateName / name
        print("\nIntroducing a hard conflict: Changing candidateName in Marksheet to different name...")
        doc_marksheet.extracted_fields["fields"]["candidateName"] = "Amit Nitin Renuke"
        
        # Re-run validator
        cross_doc_validator.validate_and_autofill(docs)
        
        name_aadhaar = doc_aadhaar.extracted_fields["fields"]["name"]
        name_lc_first = doc_lc.extracted_fields["fields"]["studentName"]["firstName"]
        
        print("\nChecking name field conflicts:")
        print(f"  Aadhaar Name field: {name_aadhaar}")
        print(f"  LC Student First Name component field: {name_lc_first}")
        
        assert name_aadhaar["value"] == ""
        assert name_aadhaar["confidence"] == 0.0
        assert name_aadhaar["conflict_flag"] is True
        assert len(name_aadhaar["sources"]) == 2
        
        assert name_lc_first["value"] == ""
        assert name_lc_first["confidence"] == 0.0
        assert name_lc_first["conflict_flag"] is True
        assert len(name_lc_first["sources"]) == 2
        print("  [OK] Conflict identification and source grouping PASSED!")
        
        # Roll back transaction to keep the DB clean
        print("\nRolling back transaction to ensure database stays clean...")
        await session.rollback()
        print("Rollback successful. DB is clean.")
        print("=" * 80)
        print("ALL DATABASE INTEGRATION TESTS PASSED SUCCESSFULLY!")
        print("=" * 80)

if __name__ == "__main__":
    asyncio.run(run_db_test())
