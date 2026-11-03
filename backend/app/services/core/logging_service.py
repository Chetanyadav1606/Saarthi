"""
Saarthi Logging Service — Structured JSON logging and sensitive data scrubbing.
Provides production-grade JSON formatting (python-json-logger) and automatic
redaction of passwords, tokens, API keys, and PII (Aadhaar).
"""

import os
import re
import sys
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Union
from pythonjsonlogger import jsonlogger

# Patterns for sensitive data redaction
_BEARER_PATTERN = re.compile(r"(?i)\bbearer\s+[a-zA-Z0-9_\-\.]+", re.IGNORECASE)
_JWT_PATTERN = re.compile(r"\beyJ[a-zA-Z0-9_\-]+\.eyJ[a-zA-Z0-9_\-]+\.[a-zA-Z0-9_\-]+\b")
_PASSWORD_KEY_PATTERN = re.compile(
    r'(?i)(["\']?(?:password|secret|token|refresh_token|access_token|api_key|razorpay_signature|key_secret)["\']?\s*[:=]\s*["\']?)([^"\'&\s,\}]+)(["\']?)'
)
_AADHAAR_PATTERN = re.compile(r"\b\d{4}[ -]?\d{4}[ -]?(\d{4})\b")


def scrub_sensitive_text(text: str) -> str:
    """Scrub tokens, passwords, JWTs, and Aadhaar numbers from plain text strings."""
    if not isinstance(text, str):
        return text

    # 1. Redact Bearer tokens
    text = _BEARER_PATTERN.sub("Bearer [SCRUBBED]", text)

    # 2. Redact full JWT strings
    text = _JWT_PATTERN.sub("[SCRUBBED_JWT]", text)

    # 3. Redact key-value secrets/passwords
    text = _PASSWORD_KEY_PATTERN.sub(r"\1[SCRUBBED]\3", text)

    # 4. Mask Aadhaar numbers to XXXX-XXXX-1234
    text = _AADHAAR_PATTERN.sub(r"XXXX-XXXX-\1", text)

    return text


def scrub_sensitive_data(data: Any) -> Any:
    """Recursively scrub sensitive keys and string values from arbitrary data structures."""
    if isinstance(data, str):
        return scrub_sensitive_text(data)
    elif isinstance(data, dict):
        scrubbed = {}
        for k, v in data.items():
            k_lower = str(k).lower()
            if any(secret_kw in k_lower for secret_kw in ("password", "secret", "token", "signature", "api_key", "authorization")):
                scrubbed[k] = "[SCRUBBED]"
            else:
                scrubbed[k] = scrub_sensitive_data(v)
        return scrubbed
    elif isinstance(data, (list, tuple)):
        return [scrub_sensitive_data(item) for item in data]
    return data


class SensitiveDataFilter(logging.Filter):
    """Logging filter that redacts credentials, tokens, and PII from LogRecords."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = scrub_sensitive_text(record.msg)

        if record.args:
            if isinstance(record.args, dict):
                record.args = scrub_sensitive_data(record.args)
            elif isinstance(record.args, (list, tuple)):
                record.args = tuple(scrub_sensitive_data(arg) for arg in record.args)

        return True


class SaarthiJsonFormatter(jsonlogger.JsonFormatter):
    """Structured JSON formatter outputting timestamp, level, logger, message, and metadata."""

    def add_fields(self, log_record: Dict[str, Any], record: logging.LogRecord, message_dict: Dict[str, Any]) -> None:
        super().add_fields(log_record, record, message_dict)
        log_record["timestamp"] = datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat()
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        if "message" in log_record and isinstance(log_record["message"], str):
            log_record["message"] = scrub_sensitive_text(log_record["message"])


def setup_logging(settings: Any) -> None:
    """Initialize root and application loggers with JSON formatting and scrubbing."""
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove existing handlers to prevent duplicate lines
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    scrub_filter = SensitiveDataFilter()

    # Determine formatter based on LOG_FORMAT setting
    log_format = getattr(settings, "LOG_FORMAT", "text").lower()
    if log_format == "json":
        formatter = SaarthiJsonFormatter(
            fmt="%(timestamp)s %(level)s %(logger)s %(message)s"
        )
    else:
        formatter = logging.Formatter(
            fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    # Console stdout handler
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setLevel(log_level)
    stdout_handler.setFormatter(formatter)
    stdout_handler.addFilter(scrub_filter)
    root_logger.addHandler(stdout_handler)

    # Optional Rotating File Handler
    log_dir = getattr(settings, "LOG_DIR", "./logs")
    log_file = getattr(settings, "LOG_FILE", "app.log")
    if log_dir and log_file:
        try:
            os.makedirs(log_dir, exist_ok=True)
            from logging.handlers import RotatingFileHandler
            file_path = os.path.join(log_dir, log_file)
            file_handler = RotatingFileHandler(
                file_path,
                maxBytes=10 * 1024 * 1024,  # 10 MB
                backupCount=5,
                encoding="utf-8",
            )
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            file_handler.addFilter(scrub_filter)
            root_logger.addHandler(file_handler)
        except Exception as e:
            root_logger.warning("Failed to initialize file logger at %s: %s", log_dir, e)

    # Adjust third-party loggers
    for uvicorn_logger in ("uvicorn", "uvicorn.access", "uvicorn.error", "uvicorn.asgi"):
        l = logging.getLogger(uvicorn_logger)
        l.handlers = []
        l.addFilter(scrub_filter)
        l.setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)

    logging.getLogger("saarthi.access").setLevel(logging.DEBUG)
    logging.getLogger("saarthi.error").setLevel(logging.DEBUG if settings.DEBUG else logging.INFO)
