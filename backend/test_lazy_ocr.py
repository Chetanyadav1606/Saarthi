"""
Tests for W1-01: Lazy-init PaddleOCR on first real OCR use.

Verifies:
1. Importing app.main does not initialize PaddleOCR or load PaddlePaddle into sys.modules.
2. OCRService starts with is_initialized=False.
3. Born-digital Tier-0 operations do not trigger PaddleOCR initialization.
4. Calling _ensure_engine() lazily initializes PaddleOCR idempotently.
5. Accessing ocr_service._ocr returns the initialized engine.
6. PaddleOCR disabled setting gracefully yields None without errors.
"""

import sys
import subprocess
from unittest.mock import patch
from app.services.ocr.ocr_service import OCRService


def test_import_main_does_not_load_paddleocr():
    """Verify in a clean process that importing app.main does NOT load paddleocr/paddle into sys.modules."""
    code = (
        "import sys\n"
        "import app.main\n"
        "from app.services.ocr.ocr_service import ocr_service\n"
        "assert not ocr_service.is_initialized, 'ocr_service should not be initialized on import'\n"
        "assert 'paddleocr' not in sys.modules, 'paddleocr should not be in sys.modules'\n"
        "assert 'paddle' not in sys.modules, 'paddle should not be in sys.modules'\n"
        "print('PADDLEOCR_NOT_LOADED_OK')\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, f"Process failed: {result.stderr}\n{result.stdout}"
    assert "PADDLEOCR_NOT_LOADED_OK" in result.stdout


def test_ocr_service_initial_state():
    """Verify a freshly instantiated OCRService is not initialized."""
    service = OCRService()
    assert service.is_initialized is False
    assert service._ocr_engine is None
    assert service._ocr_initialized is False


def test_digital_path_does_not_trigger_ocr():
    """Tier-0 text layer detection/extraction must NOT initialize PaddleOCR."""
    service = OCRService()
    # Check document info or extract_text_fast on non-existent or dummy path
    has_layer, text = service.extract_text_fast("non_existent_file.pdf")
    assert has_layer is False
    assert text == ""
    assert service.is_initialized is False
    assert service._ocr_engine is None


def test_ocr_disabled_via_flag():
    """When enable_ocr is False, _ensure_engine returns None without importing PaddleOCR."""
    service = OCRService()
    service.enable_ocr = False
    engine = service._ensure_engine()
    assert engine is None
    assert service._ocr_initialized is True
    assert service.is_initialized is False


def test_ensure_engine_idempotent():
    """_ensure_engine() should be idempotent and return the exact same instance."""
    service = OCRService()
    # Exercise the init path whatever ENABLE_OCR says (CI sets it false).
    service.enable_ocr = True
    fake_engine = object()

    def mock_class(**kw):
        return fake_engine

    with patch.dict("sys.modules", {"paddleocr": type(sys)("paddleocr")}):
        import paddleocr
        setattr(paddleocr, "PaddleOCR", mock_class)
        engine1 = service._ensure_engine()
        assert engine1 is fake_engine
        assert service.is_initialized is True

        engine2 = service._ensure_engine()
        assert engine2 is fake_engine

        # Property access
        assert service._ocr is fake_engine

        # Alias
        assert service._init_paddleocr() is fake_engine


def test_ensure_engine_handles_init_failure():
    """If PaddleOCR raises on instantiation, _ensure_engine logs warning and records None."""
    service = OCRService()

    def failing_paddle(**kw):
        raise RuntimeError("Paddle initialization crashed")

    with patch.dict("sys.modules", {"paddleocr": type(sys)("paddleocr")}):
        import paddleocr
        setattr(paddleocr, "PaddleOCR", failing_paddle)
        engine = service._ensure_engine()
        assert engine is None
        assert service._ocr_initialized is True
        assert service.is_initialized is False
