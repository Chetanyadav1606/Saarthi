"""
Regression tests for the regex layer of document extraction and classification.
Each case reproduces a mis-extraction found when cross-checking the patterns
against OCR-style text (values spilling over lines, wrong denominators, etc.).
"""

import pytest

from app.services.extraction.document_classifier import DocumentClassifier, score_ocr_text
from app.services.extraction.document_extractor import document_extractor as X
from app.services.extraction.extraction_pipeline import normalize_field


def _value(result, key):
    item = result.get(key)
    return item.get("value") if isinstance(item, dict) else item


class TestValuesStayOnOneLine:
    def test_student_name(self):
        assert X._extract_name("Name : RAHUL RAMESH CHAVAN\nSeat No : 123456") == "Rahul Ramesh Chavan"

    def test_mother_name(self):
        assert X._extract_mother_name("Mother's Name : SUNITA\nNationality : Indian") == "Sunita"

    def test_school_lc_caste_and_nationality(self):
        lc = X._extract_school_lc_strict(
            "Name of the pupil: Rahul Chavan\nReligion & Caste : Hindu Maratha\n"
            "Nationality : Indian\nDate of Birth: 15/08/2006"
        )
        assert _value(lc, "caste") == "Hindu Maratha"
        assert _value(lc, "nationality") == "Indian"

    def test_school_name_does_not_join_next_line(self):
        lc = X._extract_school_lc_strict("St. Xavier's High School\n        School Leaving Certificate")
        assert _value(lc, "last_school_attended") == "St. Xavier'S High School"


class TestBoards:
    def test_labelled_board(self):
        clc = X._extract_college_lc_strict("Board : Maharashtra")
        assert _value(clc, "board") == "MAHARASHTRA"

    def test_board_of_header_is_not_the_word_of(self):
        clc = X._extract_college_lc_strict(
            "Maharashtra State Board of Secondary and Higher Secondary Education\n"
            "Last college attended: Fergusson College"
        )
        assert _value(clc, "board") == "Maharashtra State Board Of Secondary And Higher Secondary Education"


    def test_keyword_fallback_needs_whole_words(self):
        assert X._extract_board("Statement of marks\nApplication no 1234\nSeat No M123456") is None
        assert X._extract_board("CBSE\nAll India Secondary School Examination") == "Cbse"


class TestMarks:
    def test_ssc_percentage_uses_printed_maximum(self):
        assert _value(X._extract_ssc("Total Marks Obtained : 520/650"), "percentage") == "80.0"

    def test_ssc_percentage_default_out_of_500(self):
        assert _value(X._extract_ssc("Total Marks Obtained : 417"), "percentage") == "83.4"

    def test_hsc_grace_total_out_of_600(self):
        r = X._extract_hsc("Higher Secondary Certificate\nTotal 450+5\nPercentage 75.83")
        assert _value(r, "total_marks") == "455/600"
        assert _value(r, "percentage") == "75.83"


class TestAadhaar:
    def test_gender_ignores_f_slash_o(self):
        a = X._extract_aadhaar_strict("Government of India\nRahul Chavan\nDOB: 15/08/2006\nF/O: Ramesh\nMALE\n1234 5678 9012")
        assert _value(a, "gender") == "Male"

    def test_gender_letter_after_label(self):
        assert _value(X._extract_aadhaar_strict("Gender: F\nDOB: 01/01/2006"), "gender") == "Female"

    def test_gender_hindi(self):
        assert _value(X._extract_aadhaar_strict("महिला / FEMALE"), "gender") == "Female"

    def test_last_four_not_taken_from_vid(self):
        a = X._extract_aadhaar_strict("VID : 9111 2222 3333 4444\nAadhaar No. 1234 5678 9012\nMale")
        assert _value(a, "masked_aadhaar") == "XXXX XXXX 9012"

    @pytest.mark.parametrize("dob", ["15.08.2006", "5/8/2006", "15-08-2006"])
    def test_dob_formats(self, dob):
        assert _value(X._extract_aadhaar_strict(f"Rahul Chavan\nDOB: {dob}\nMale"), "dob") == dob


class TestClassifier:
    def test_high_school_is_not_an_hsc_signal(self):
        scores = score_ocr_text("Name of the school: St. Mary High School\nClass certificate")
        assert scores["hsc_result"] == 0
        assert scores["ssc_result"] == 0

    def test_dotted_abbreviations_still_count(self):
        assert score_ocr_text("S.S.C. Examination March 2022")["ssc_result"] >= 3
        assert score_ocr_text("H.S.C. Examination March 2024")["hsc_result"] >= 3

    def test_pan_number_detected(self):
        doc_type, _, _ = DocumentClassifier().classify("INCOME TAX DEPARTMENT\nABCDE1234F\nRahul Chavan")
        assert doc_type == "pan_card"


class TestDateNormalisation:
    @pytest.mark.parametrize(
        "raw, iso",
        [
            ("15/08/2006", "2006-08-15"),
            ("5/8/2006", "2006-08-05"),
            ("15.08.2006", "2006-08-15"),
            ("15-08-2006", "2006-08-15"),
            ("2006/08/15", "2006-08-15"),
            ("15 Aug 2006", "2006-08-15"),
        ],
    )
    def test_dob(self, raw, iso):
        assert normalize_field(raw, "dateOfBirth") == iso
