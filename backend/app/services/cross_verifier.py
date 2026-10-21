"""
Cross-Verification & Consistency Service.

Performs fuzzy matching, cross-document consistency checks, and weighted verification
scoring between student-provided application data and OCR-extracted document records.
"""

import re
import uuid
import logging
from datetime import datetime, date
from difflib import SequenceMatcher
from typing import Dict, Any, List, Optional

from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.admission_application import AdmissionApplication

logger = logging.getLogger(__name__)

HONORIFICS = {"MR", "MRS", "MS", "SHRI", "SHREE", "SMT", "KUMAR", "KUMARI", "DR", "MASTER"}


# ─────────────────────────────────────────────────────────────────────────────
# Normalization & Fuzzy Similarity Utilities
# ─────────────────────────────────────────────────────────────────────────────

def normalize_text(text: Optional[str]) -> str:
    """Normalize text by trimming, uppercasing, and collapsing whitespace."""
    if not text:
        return ""
    cleaned = re.sub(r"[^\w\s]", " ", str(text).upper())
    return " ".join(cleaned.split())


def get_name_tokens(name: Optional[str]) -> List[str]:
    """Tokenize a name and remove common Indian honorifics."""
    norm = normalize_text(name)
    tokens = [t for t in norm.split() if t not in HONORIFICS and len(t) > 1]
    return tokens


def name_similarity(name1: Optional[str], name2: Optional[str]) -> float:
    """
    Compute similarity between Indian names regardless of token order.
    Handles 'SURNAME FIRST MIDDLE' vs 'FIRST MIDDLE SURNAME' permutations.
    """
    if not name1 or not name2:
        return 0.0

    tokens1 = set(get_name_tokens(name1))
    tokens2 = set(get_name_tokens(name2))

    if not tokens1 or not tokens2:
        return 0.0

    # Exact token set match (permutation invariant)
    if tokens1 == tokens2:
        return 1.0

    # Token overlap (Jaccard similarity)
    intersection = tokens1.intersection(tokens2)
    union = tokens1.union(tokens2)
    jaccard = len(intersection) / len(union)

    # Substring / character ratio fallback
    seq_ratio = SequenceMatcher(None, " ".join(sorted(tokens1)), " ".join(sorted(tokens2))).ratio()

    # Blend token Jaccard and character sequence ratio
    score = (jaccard * 0.6) + (seq_ratio * 0.4)
    return round(min(1.0, max(0.0, score)), 3)


def parse_date_to_iso(val: Any) -> Optional[str]:
    """Robustly parse various Indian date formats into YYYY-MM-DD."""
    if not val:
        return None
    if isinstance(val, (date, datetime)):
        return val.strftime("%Y-%m-%d")

    s = str(val).strip()
    # Try YYYY-MM-DD
    m_iso = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$", s)
    if m_iso:
        y, m, d = m_iso.groups()
        return f"{y}-{m.zfill(2)}-{d.zfill(2)}"

    # Try DD-MM-YYYY or DD/MM/YYYY or DD.MM.YYYY
    m_dmy = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s)
    if m_dmy:
        d, m, y = m_dmy.groups()
        if len(y) == 2:
            y = "20" + y if int(y) < 50 else "19" + y
        return f"{y}-{m.zfill(2)}-{d.zfill(2)}"

    return None


def date_similarity(d1: Any, d2: Any) -> float:
    """Compare two dates for exact or close match."""
    iso1 = parse_date_to_iso(d1)
    iso2 = parse_date_to_iso(d2)

    if not iso1 or not iso2:
        return 0.0

    if iso1 == iso2:
        return 1.0

    # Partial match: same year and month
    if iso1[:7] == iso2[:7]:
        return 0.7

    # Same year only
    if iso1[:4] == iso2[:4]:
        return 0.4

    return 0.0


def aadhaar_similarity(num1: Optional[str], num2: Optional[str]) -> float:
    """Compare Aadhaar numbers, supporting masked formats (e.g. XXXX-XXXX-1234)."""
    if not num1 or not num2:
        return 0.0

    digits1 = "".join(filter(str.isdigit, str(num1)))
    digits2 = "".join(filter(str.isdigit, str(num2)))

    if len(digits1) == 12 and len(digits2) == 12:
        return 1.0 if digits1 == digits2 else 0.0

    # If one or both are masked (only 4 digits available)
    last4_1 = digits1[-4:] if len(digits1) >= 4 else digits1
    last4_2 = digits2[-4:] if len(digits2) >= 4 else digits2

    if len(last4_1) == 4 and len(last4_2) == 4:
        return 0.95 if last4_1 == last4_2 else 0.0

    return 0.0


def numeric_percentage_similarity(p1: Any, p2: Any) -> float:
    """Compare percentage marks with tolerance."""
    if p1 is None or p2 is None:
        return 0.0
    try:
        f1 = float(str(p1).replace("%", "").strip())
        f2 = float(str(p2).replace("%", "").strip())
        diff = abs(f1 - f2)
        if diff <= 0.01:
            return 1.0
        if diff <= 0.5:
            return 0.9
        if diff <= 2.0:
            return 0.7
        return 0.0
    except (ValueError, TypeError):
        return 0.0


# ─────────────────────────────────────────────────────────────────────────────
# CrossVerifier Engine
# ─────────────────────────────────────────────────────────────────────────────

class CrossVerifier:
    """Performs deep cross-document and application verification."""

    # Category Weights for overall score
    WEIGHT_IDENTITY = 0.35     # Name, DOB, Gender
    WEIGHT_GOVT_ID = 0.25      # Aadhaar number and address
    WEIGHT_ACADEMICS = 0.25    # 10th/12th scores, seat numbers, school
    WEIGHT_DEMOGRAPHICS = 0.15 # Category, parents, nationality

    def _extract_canonical_fields(self, documents: List[Document]) -> Dict[str, Any]:
        """Combine extracted document records into canonical field mappings."""
        canonical = {
            "name": {},
            "dob": {},
            "gender": {},
            "aadhaar_number": {},
            "pincode": {},
            "city": {},
            "state": {},
            "ssc_marks": {},
            "ssc_seat_no": {},
            "ssc_passing_year": {},
            "ssc_board": {},
            "hsc_marks": {},
            "hsc_seat_no": {},
            "hsc_passing_year": {},
            "hsc_board": {},
            "previous_institution": {},
            "mother_name": {},
            "nationality": {},
            "category": {},
        }

        for doc in documents:
            doc_type = doc.document_type
            raw_ext = doc.extracted_fields or {}
            fields = raw_ext.get("fields", raw_ext)
            if not isinstance(fields, dict):
                continue

            # 1. Aadhaar
            if doc_type == "aadhaar":
                if fields.get("name"):
                    canonical["name"][doc_type] = str(fields["name"])
                dob = fields.get("dateOfBirth") or fields.get("yearOfBirth")
                if dob:
                    canonical["dob"][doc_type] = str(dob)
                if fields.get("gender"):
                    canonical["gender"][doc_type] = str(fields["gender"])
                if fields.get("aadhaarNumber"):
                    canonical["aadhaar_number"][doc_type] = str(fields["aadhaarNumber"])

                addr = fields.get("address", {})
                if isinstance(addr, dict):
                    if addr.get("pincode"):
                        canonical["pincode"][doc_type] = str(addr["pincode"])
                    if addr.get("district") or addr.get("villageOrCity"):
                        canonical["city"][doc_type] = str(addr.get("district") or addr.get("villageOrCity"))
                    if addr.get("state"):
                        canonical["state"][doc_type] = str(addr["state"])

            # 2. SSC Marksheet
            elif doc_type == "ssc_marksheet":
                if fields.get("candidateName"):
                    canonical["name"][doc_type] = str(fields["candidateName"])
                if fields.get("percentage"):
                    canonical["ssc_marks"][doc_type] = str(fields["percentage"])
                if fields.get("seatNumber"):
                    canonical["ssc_seat_no"][doc_type] = str(fields["seatNumber"])
                if fields.get("examYear"):
                    canonical["ssc_passing_year"][doc_type] = str(fields["examYear"])
                if fields.get("board"):
                    canonical["ssc_board"][doc_type] = str(fields["board"])
                if fields.get("motherName"):
                    canonical["mother_name"][doc_type] = str(fields["motherName"])

            # 3. HSC Leaving Certificate / Junior College LC
            elif doc_type in ("hsc_leaving_certificate", "leaving_certificate"):
                s_name = fields.get("studentName")
                if isinstance(s_name, dict):
                    full = " ".join(filter(None, [s_name.get("firstName"), s_name.get("middleName"), s_name.get("surname")]))
                    if full:
                        canonical["name"][doc_type] = full
                elif s_name:
                    canonical["name"][doc_type] = str(s_name)

                if fields.get("dateOfBirth"):
                    canonical["dob"][doc_type] = str(fields["dateOfBirth"])
                if fields.get("lastSchoolAttended"):
                    canonical["previous_institution"][doc_type] = str(fields["lastSchoolAttended"])
                if fields.get("motherName"):
                    canonical["mother_name"][doc_type] = str(fields["motherName"])
                if fields.get("nationality"):
                    canonical["nationality"][doc_type] = str(fields["nationality"])
                if fields.get("caste") or fields.get("religion"):
                    canonical["category"][doc_type] = str(fields.get("caste") or fields.get("religion"))
                if fields.get("board"):
                    canonical["hsc_board"][doc_type] = str(fields["board"])

            # 4. HSC Marksheet
            elif doc_type == "hsc_marksheet":
                if fields.get("candidateName"):
                    canonical["name"][doc_type] = str(fields["candidateName"])
                if fields.get("percentage"):
                    canonical["hsc_marks"][doc_type] = str(fields["percentage"])
                if fields.get("seatNumber"):
                    canonical["hsc_seat_no"][doc_type] = str(fields["seatNumber"])
                if fields.get("examYear"):
                    canonical["hsc_passing_year"][doc_type] = str(fields["examYear"])
                if fields.get("board"):
                    canonical["hsc_board"][doc_type] = str(fields["board"])

        return canonical

    def verify_cross_documents(self, canonical: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Verify consistency across uploaded documents (Doc vs Doc)."""
        checks = []

        # Name consistency across docs
        name_sources = canonical.get("name", {})
        if len(name_sources) >= 2:
            sources = list(name_sources.keys())
            for i in range(len(sources)):
                for j in range(i + 1, len(sources)):
                    s1, s2 = sources[i], sources[j]
                    n1, n2 = name_sources[s1], name_sources[s2]
                    sim = name_similarity(n1, n2)
                    checks.append({
                        "check": "cross_doc_name",
                        "doc1": s1,
                        "value1": n1,
                        "doc2": s2,
                        "value2": n2,
                        "score": sim,
                        "passed": sim >= 0.85,
                        "description": f"Name match between {s1} and {s2}",
                    })

        # DOB consistency across docs
        dob_sources = canonical.get("dob", {})
        if len(dob_sources) >= 2:
            sources = list(dob_sources.keys())
            for i in range(len(sources)):
                for j in range(i + 1, len(sources)):
                    s1, s2 = sources[i], sources[j]
                    d1, d2 = dob_sources[s1], dob_sources[s2]
                    sim = date_similarity(d1, d2)
                    checks.append({
                        "check": "cross_doc_dob",
                        "doc1": s1,
                        "value1": d1,
                        "doc2": s2,
                        "value2": d2,
                        "score": sim,
                        "passed": sim >= 0.90,
                        "description": f"DOB match between {s1} and {s2}",
                    })

        # Mother Name consistency across docs
        m_sources = canonical.get("mother_name", {})
        if len(m_sources) >= 2:
            sources = list(m_sources.keys())
            n1, n2 = m_sources[sources[0]], m_sources[sources[1]]
            sim = name_similarity(n1, n2)
            checks.append({
                "check": "cross_doc_mother_name",
                "doc1": sources[0],
                "value1": n1,
                "doc2": sources[1],
                "value2": n2,
                "score": sim,
                "passed": sim >= 0.80,
                "description": f"Mother's name match between {sources[0]} and {sources[1]}",
            })

        return checks

    def verify_student_against_documents(
        self, app: AdmissionApplication, canonical: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Verify student's self-reported application fields against extracted docs."""
        field_results = []

        # 1. Full Name
        doc_names = canonical.get("name", {})
        if doc_names:
            best_doc, best_val = max(doc_names.items(), key=lambda item: name_similarity(app.full_name, item[1]))
            sim = name_similarity(app.full_name, best_val)
            field_results.append({
                "field": "full_name",
                "category": "identity",
                "student_value": app.full_name,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": sim,
                "verified": sim >= 0.85,
            })

        # 2. Date of Birth
        doc_dobs = canonical.get("dob", {})
        if doc_dobs:
            best_doc, best_val = next(iter(doc_dobs.items()))
            sim = date_similarity(app.date_of_birth, best_val)
            field_results.append({
                "field": "date_of_birth",
                "category": "identity",
                "student_value": str(app.date_of_birth) if app.date_of_birth else None,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": sim,
                "verified": sim >= 0.90,
            })

        # 3. Gender
        doc_genders = canonical.get("gender", {})
        if doc_genders:
            best_doc, best_val = next(iter(doc_genders.items()))
            norm_student = normalize_text(app.gender)
            norm_doc = normalize_text(best_val)
            match = norm_student in norm_doc or norm_doc in norm_student
            field_results.append({
                "field": "gender",
                "category": "identity",
                "student_value": app.gender,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": 1.0 if match else 0.0,
                "verified": match,
            })

        # 4. Aadhaar
        doc_aadhaar = canonical.get("aadhaar_number", {})
        if doc_aadhaar:
            best_doc, best_val = next(iter(doc_aadhaar.items()))
            sim = aadhaar_similarity(app.aadhaar_masked, best_val)
            field_results.append({
                "field": "aadhaar_masked",
                "category": "govt_id",
                "student_value": app.aadhaar_masked,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": sim,
                "verified": sim >= 0.90,
            })

        # 5. Pincode & State
        doc_pincode = canonical.get("pincode", {})
        if doc_pincode:
            best_doc, best_val = next(iter(doc_pincode.items()))
            match = str(app.postal_code).strip() == str(best_val).strip()
            field_results.append({
                "field": "postal_code",
                "category": "govt_id",
                "student_value": app.postal_code,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": 1.0 if match else 0.0,
                "verified": match,
            })

        # 6. SSC Marksheet (percentage_10, seat_no_10)
        doc_ssc_marks = canonical.get("ssc_marks", {})
        if doc_ssc_marks:
            best_doc, best_val = next(iter(doc_ssc_marks.items()))
            sim = numeric_percentage_similarity(app.percentage_10, best_val)
            field_results.append({
                "field": "percentage_10",
                "category": "academics",
                "student_value": app.percentage_10,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": sim,
                "verified": sim >= 0.90,
            })

        doc_ssc_seat = canonical.get("ssc_seat_no", {})
        if doc_ssc_seat:
            best_doc, best_val = next(iter(doc_ssc_seat.items()))
            match = normalize_text(app.seat_no_10) == normalize_text(best_val)
            field_results.append({
                "field": "seat_no_10",
                "category": "academics",
                "student_value": app.seat_no_10,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": 1.0 if match else 0.0,
                "verified": match,
            })

        # 7. Previous Institution / College
        doc_inst = canonical.get("previous_institution", {})
        if doc_inst:
            best_doc, best_val = next(iter(doc_inst.items()))
            sim = SequenceMatcher(None, normalize_text(app.previous_institution), normalize_text(best_val)).ratio()
            field_results.append({
                "field": "previous_institution",
                "category": "academics",
                "student_value": app.previous_institution,
                "document_value": best_val,
                "source_doc": best_doc,
                "score": round(sim, 3),
                "verified": sim >= 0.70,
            })

        return field_results

    def compute_weighted_verification_score(
        self, field_results: List[Dict[str, Any]], cross_doc_results: List[Dict[str, Any]]
    ) -> float:
        """Calculate weighted score from 0.0 to 1.0 based on field categories."""
        if not field_results and not cross_doc_results:
            return 0.0

        scores_by_cat = {
            "identity": [],
            "govt_id": [],
            "academics": [],
            "demographics": [],
        }

        for r in field_results:
            cat = r.get("category", "identity")
            scores_by_cat[cat].append(r.get("score", 0.0))

        # Include cross-document consistency in identity
        for c in cross_doc_results:
            scores_by_cat["identity"].append(c.get("score", 0.0))

        cat_averages = {}
        for cat, scores in scores_by_cat.items():
            cat_averages[cat] = sum(scores) / len(scores) if scores else 1.0

        overall = (
            (cat_averages["identity"] * self.WEIGHT_IDENTITY)
            + (cat_averages["govt_id"] * self.WEIGHT_GOVT_ID)
            + (cat_averages["academics"] * self.WEIGHT_ACADEMICS)
            + (cat_averages["demographics"] * self.WEIGHT_DEMOGRAPHICS)
        )

        return round(min(1.0, max(0.0, overall)), 2)

    async def verify_student_application(
        self, session: AsyncSession, student_id: uuid.UUID
    ) -> Dict[str, Any]:
        """Main orchestrator: loads application and documents, performs verification."""
        # Load application
        app_stmt = select(AdmissionApplication).where(AdmissionApplication.user_id == student_id)
        res_app = await session.execute(app_stmt)
        application = res_app.scalar_one_or_none()

        if not application:
            return {
                "success": False,
                "status": "NO_APPLICATION",
                "message": "No admission application found for this student.",
                "verification_score": 0.0,
            }

        # Load all documents
        doc_stmt = select(Document).where(Document.user_id == student_id)
        res_docs = await session.execute(doc_stmt)
        documents = res_docs.scalars().all()

        if not documents:
            return {
                "success": False,
                "status": "NO_DOCUMENTS",
                "message": "No documents uploaded for verification.",
                "verification_score": 0.0,
            }

        # Extract canonical fields from documents
        canonical = self._extract_canonical_fields(documents)

        # Run cross-doc and student checks
        cross_doc_checks = self.verify_cross_documents(canonical)
        field_checks = self.verify_student_against_documents(application, canonical)

        # Calculate score
        score = self.compute_weighted_verification_score(field_checks, cross_doc_checks)

        # Status determination
        if score >= 0.85:
            status = "AUTO_VERIFIED"
        elif score >= 0.50:
            status = "NEEDS_REVIEW"
        else:
            status = "REJECTED"

        # Discrepancies
        discrepancies = [
            f for f in field_checks if not f.get("verified") and f.get("student_value")
        ]

        # Recommended auto-fill updates for missing application fields
        auto_fill_recommendations = {}
        for field, mapping in [
            ("full_name", canonical.get("name")),
            ("date_of_birth", canonical.get("dob")),
            ("gender", canonical.get("gender")),
            ("aadhaar_masked", canonical.get("aadhaar_number")),
            ("postal_code", canonical.get("pincode")),
            ("city", canonical.get("city")),
            ("state", canonical.get("state")),
            ("board_10", canonical.get("ssc_board")),
            ("percentage_10", canonical.get("ssc_marks")),
            ("seat_no_10", canonical.get("ssc_seat_no")),
            ("passing_year_10", canonical.get("ssc_passing_year")),
            ("board_12", canonical.get("hsc_board")),
            ("percentage_12", canonical.get("hsc_marks")),
            ("seat_no_12", canonical.get("hsc_seat_no")),
            ("passing_year_12", canonical.get("hsc_passing_year")),
            ("previous_institution", canonical.get("previous_institution")),
            ("nationality", canonical.get("nationality")),
            ("category", canonical.get("category")),
            ("guardian_name", canonical.get("mother_name")),
        ]:
            cur_val = getattr(application, field, None)
            if not cur_val and mapping:
                val = next(iter(mapping.values()))
                if val:
                    auto_fill_recommendations[field] = val

        return {
            "success": True,
            "status": status,
            "verification_score": score,
            "verification_percent": int(score * 100),
            "field_checks": field_checks,
            "cross_doc_checks": cross_doc_checks,
            "discrepancies": discrepancies,
            "auto_fill_recommendations": auto_fill_recommendations,
            "documents_analyzed": len(documents),
        }


cross_verifier = CrossVerifier()
