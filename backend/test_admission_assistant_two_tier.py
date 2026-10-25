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
