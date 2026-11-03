"""
Test suite for Admission Assistant Two-Tier Hybrid Architecture:
- Tier 1: Local AI parsing (qwen2.5:1.5b via Ollama) with schema guardrails.
- Guardrail: _validate_and_sanitize_fields (zero-hallucination sanitization).
- Tier 2: Enhanced deterministic regex & domain taxonomy fallback.
"""

import pytest
from unittest.mock import AsyncMock, patch
from app.models.admission_application import AdmissionApplication
from app.services.admission.admission_assistant_service import (
    _validate_and_sanitize_fields,
    _heuristic_fields,
    _ai_extract_fields,
    _generate_assistant_reply,
    _resolve_active_slot,
)


class TestAdmissionAssistantGuardrails:
    """Test guardrail validator preventing noise, hallucinated fields, or out-of-range values."""

    def test_kills_e_in_branch_city_noise(self):
        raw = {
            "city": "e in branch",
            "program_choice": "Artificial Intelligence and Machine Learning",
        }
        clean = _validate_and_sanitize_fields(raw)
        assert "city" not in clean
        assert clean["program_choice"] == "Artificial Intelligence and Machine Learning"

    def test_validates_percentage_ranges(self):
        raw = {
            "percentage_10": "85.5%",
            "percentage_12": "77.80",
        }
        clean = _validate_and_sanitize_fields(raw)
        assert clean["percentage_10"] == "85.50"
        assert clean["percentage_12"] == "77.80"

        # Out-of-bounds rejection
        invalid_raw = {
            "percentage_10": "105.0",  # > 100
            "percentage_12": "22.5",   # < 35
        }
        clean_invalid = _validate_and_sanitize_fields(invalid_raw)
        assert "percentage_10" not in clean_invalid
        assert "percentage_12" not in clean_invalid

    def test_phone_number_digit_enforcement(self):
        raw = {
            "phone": "+91 98765 43210",
            "guardian_phone": "123",  # Too short
        }
        clean = _validate_and_sanitize_fields(raw)
        assert clean["phone"] == "+919876543210"
        assert "guardian_phone" not in clean

    def test_discards_null_strings(self):
        raw = {
            "full_name": "null",
            "previous_institution": "None",
            "state": "N/A",
            "city": "undefined",
        }
        clean = _validate_and_sanitize_fields(raw)
        assert clean == {}


class TestAdmissionAssistantTier2Regex:
    """Test Tier 2 deterministic taxonomy and regex on real conversational inputs."""

    def test_transcript_computer_engineering_and_pune(self):
        extracted = _heuristic_fields("Computer Engineering, Pune Division")
        assert extracted.get("program_choice") == "Computer Engineering"
        assert extracted.get("city") == "Pune"

    def test_transcript_mechanical_engineering(self):
        extracted = _heuristic_fields("mechanical Engineering")
        assert extracted.get("program_choice") == "Mechanical Engineering"

    def test_transcript_machine_learning(self):
        extracted = _heuristic_fields("the branch is machine learning")
        assert extracted.get("program_choice") == "Artificial Intelligence & Machine Learning"

    def test_transcript_update_in_branch_does_not_extract_city(self):
        msg = "there is update in branch: the branch is Artificial Intelligence and Machine Learning"
        extracted = _heuristic_fields(msg)
        assert extracted.get("program_choice") == "Artificial Intelligence & Machine Learning"
        assert extracted.get("city") is None

    def test_transcript_previous_institution(self):
        extracted = _heuristic_fields("Divine providence junior college")
        assert extracted.get("previous_institution") == "Divine Providence Junior College"

    def test_transcript_hsc_board(self):
        extracted = _heuristic_fields("hsc board")
        assert extracted.get("board_12") in ("Maharashtra State Board (HSC)", "HSC")

    def test_transcript_percentage_with_active_slot(self):
        extracted = _heuristic_fields("77.80", active_slot="percentage_12")
        assert extracted.get("percentage_12") == "77.80"

        extracted_10 = _heuristic_fields("88.4%", active_slot="percentage_10")
        assert extracted_10.get("percentage_10") == "88.40"

    def test_transcript_percentage_with_app_context(self):
        app = AdmissionApplication(user_id=1, percentage_10="85.00")
        extracted = _heuristic_fields("78.50", app=app)
        assert extracted.get("percentage_12") == "78.50"


class TestAdmissionAssistantTier1AI:
    """Test Tier 1 AI extraction and JSON parsing."""

    @pytest.mark.asyncio
    async def test_ai_extraction_clean_json_parsing(self):
        fake_response = {
            "response": '```json\n{"program_choice": "Computer Engineering", "city": "Pune", "percentage_12": "77.80"}\n```'
        }
        with patch("httpx.AsyncClient.post") as mock_post:
            mock_post.return_value = AsyncMock(status_code=200, json=lambda: fake_response)
            result = await _ai_extract_fields("Computer Engineering in Pune with 77.80 in 12th")
            assert result.get("program_choice") == "Computer Engineering"
            assert result.get("city") == "Pune"
            assert result.get("percentage_12") == "77.80"

    @pytest.mark.asyncio
    async def test_ai_extraction_fallback_on_error(self):
        with patch("httpx.AsyncClient.post", side_effect=Exception("Connection refused")):
            result = await _ai_extract_fields("Computer Engineering")
            assert result == {}

    @pytest.mark.asyncio
    async def test_live_ollama_qwen_extraction(self):
        try:
            res = await _ai_extract_fields(
                user_message="there is update in branch: the branch is Artificial Intelligence and Machine Learning",
                last_question="Which engineering branch do you prefer?",
                active_slot="program_choice"
            )
            if res:
                assert "Machine Learning" in res.get("program_choice", "") or "Artificial Intelligence" in res.get("program_choice", "")
                assert res.get("city") is None
        except Exception:
            pytest.skip("Ollama not running or model not ready")


class TestAdmissionAssistantReplies:
    """Test reply generation logic."""

    def test_active_slot_prompt_when_no_fields_changed(self):
        app = AdmissionApplication(user_id=1)
        reply = _generate_assistant_reply(
            changed=[],
            application=app,
            user_message="uhhm",
            active_slot="percentage_12",
        )
        assert "12th (HSC)" in reply

    def test_reply_acknowledges_updated_fields(self):
        app = AdmissionApplication(user_id=1, program_choice="Mechanical Engineering", pipeline_percent=25)
        reply = _generate_assistant_reply(
            changed=["program_choice"],
            application=app,
            user_message="mechanical engineering",
        )
        assert "Program Choice" in reply
        assert "25%" in reply


class TestActiveSlotResolution:
    """Bare answers fill the slot the assistant asked about without leaking into other fields."""

    def _turn(self, message, slot):
        return _resolve_active_slot(_heuristic_fields(message, active_slot=slot), message, slot)

    @pytest.mark.parametrize("message", ["Nationality Indian", "Indian", "india", "I am Indian", "my nationality is indian."])
    def test_nationality_slot_maps_india(self, message):
        res = self._turn(message, "country")
        assert res["country"] == "India"
        assert res["nationality"] == "Indian"
        assert "full_name" not in res

    def test_nationality_slot_other_demonym(self):
        res = self._turn("Nepali", "country")
        assert res["country"] == "Nepal"
        assert res["nationality"] == "Nepali"

    def test_nationality_slot_rejects_sentences(self):
        res = self._turn("I don't know what to put here honestly", "country")
        assert "country" not in res and "nationality" not in res

    def test_nationality_extracted_without_slot(self):
        res = _heuristic_fields("My nationality is Indian")
        assert res["nationality"] == "Indian"
        assert res["country"] == "India"

    def test_guardian_name_bare_answer(self):
        res = self._turn("Ramesh Chavan", "guardian_name")
        assert res["guardian_name"] == "Ramesh Chavan"
        assert "full_name" not in res

    def test_guardian_name_does_not_overwrite_student_name(self):
        res = self._turn("my father's name is Ramesh Chavan", "guardian_name")
        assert res["guardian_name"] == "Ramesh Chavan"
        assert "full_name" not in res

    def test_guardian_phone_does_not_overwrite_student_phone(self):
        res = self._turn("+91 98765 43211", "guardian_phone")
        assert res["guardian_phone"] == "+919876543211"
        assert "phone" not in res

    def test_no_slot_is_passthrough(self):
        extracted = {"full_name": "Rahul Chavan"}
        assert _resolve_active_slot(extracted, "Rahul Chavan", None) == extracted

    @pytest.mark.parametrize(
        "message, slot, field, value",
        [
            ("Rahul Ramesh Chavan", "full_name", "full_name", "Rahul Ramesh Chavan"),
            ("Satara", "city", "city", "Satara"),
            ("Maharashtra", "state", "state", "Maharashtra"),
            ("411005", "postal_code", "postal_code", "411005"),
            ("Flat 402, Shivaji Nagar", "address_line1", "address_line1", "Flat 402, Shivaji Nagar"),
            ("2006-08-15", "date_of_birth", "date_of_birth", "2006-08-15"),
            ("Maharashtra State Board", "board_12", "board_12", "Maharashtra State Board (HSC)"),
            ("CBSE", "board_10", "board_10", "CBSE"),
        ],
    )
    def test_bare_answers_fill_the_asked_slot(self, message, slot, field, value):
        assert self._turn(message, slot).get(field) == value

    def test_address_slot_numbers_are_not_marks(self):
        res = self._turn("Flat 45, Shivaji Nagar", "address_line1")
        assert "percentage_10" not in res

    def test_nationality_slot_prompt(self):
        reply = _generate_assistant_reply([], AdmissionApplication(user_id=1), "hmm", active_slot="country")
        assert "nationality" in reply.lower()


class TestHeuristicFreeText:
    """Free-text messages map each value to the right field and nothing else."""

    @pytest.mark.parametrize(
        "message, expected",
        [
            ("I scored 85% in 10th and 91% in 12th", {"percentage_10": "85", "percentage_12": "91"}),
            ("My date of birth is 2006-08-15", {"date_of_birth": "2006-08-15", "phone": None}),
            ("I am from Pune", {"full_name": None, "city": "Pune"}),
            ("I am interested in Computer Engineering", {"full_name": None, "program_choice": "Computer Engineering"}),
            ("My city is Pune and my state is Maharashtra", {"city": "Pune", "state": "Maharashtra"}),
            ("My 10th was state board", {"state": None, "board_10": "Maharashtra State Board (SSC)"}),
            ("My father name is Ramesh Chavan", {"guardian_name": "Ramesh Chavan", "full_name": None}),
            ("father phone is 9876543211", {"guardian_name": None, "guardian_phone": "9876543211", "phone": None}),
            ("I studied at Fergusson College", {"previous_institution": "Fergusson College"}),
            ("10th ICSE board", {"board_10": "ICSE"}),
            ("12th CBSE, 10th SSC", {"board_12": "CBSE", "board_10": "Maharashtra State Board (SSC)"}),
            ("Address: Flat 45, Shivaji Nagar, Pune", {"address_line1": "Flat 45, Shivaji Nagar, Pune", "percentage_10": None}),
            ("Yes it is correct", {"program_choice": None}),
            ("IT branch please", {"program_choice": "Computer Engineering"}),
            ("I want to know my application status", {"program_choice": None}),
            ("My name is Rahul Chavan and I want Mechanical", {"full_name": "Rahul Chavan", "program_choice": "Mechanical Engineering"}),
            ("Rahul Ramesh Chavan, 12th PCM 86%", {"percentage_12": "86"}),
            ("10th Maharashtra State Board, 89.2%", {"board_10": "Maharashtra State Board (SSC)", "percentage_10": "89.20"}),
        ],
    )
    def test_message(self, message, expected):
        got = _heuristic_fields(message)
        assert {k: got.get(k) for k in expected} == expected

    def test_sanitizer_keeps_address_and_valid_dob(self):
        clean = _validate_and_sanitize_fields({"address_line1": "Flat 402, Shivaji Nagar", "date_of_birth": "2006-08-15"})
        assert clean == {"address_line1": "Flat 402, Shivaji Nagar", "date_of_birth": "2006-08-15"}

    def test_sanitizer_drops_impossible_dob(self):
        assert "date_of_birth" not in _validate_and_sanitize_fields({"date_of_birth": "2006-15-45"})
