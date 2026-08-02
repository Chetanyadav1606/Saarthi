"""
Input sanitization for user messages before agent processing.
Strips HTML, SQL injection attempts, and excessive whitespace.
"""

from __future__ import annotations

import re

_MAX_MESSAGE_LENGTH = 2000


def sanitize_message(text: str) -> str:
    if not isinstance(text, str):
        return ""

    text = text.strip()

    if len(text) > _MAX_MESSAGE_LENGTH:
        text = text[:_MAX_MESSAGE_LENGTH]

    text = _strip_html(text)
    text = _strip_sql_injection(text)
    text = _normalize_whitespace(text)

    if len(text) > _MAX_MESSAGE_LENGTH:
        text = text[:_MAX_MESSAGE_LENGTH]

    return text


def _strip_html(text: str) -> str:
    text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.I | re.S)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return text


def _strip_sql_injection(text: str) -> str:
    patterns = [
        r"\b(?:DROP|ALTER|TRUNCATE|DELETE|INSERT|UPDATE|CREATE|GRANT|REVOKE)\b",
        r"\bOR\s+1\s*=\s*1\b",
        r"\bUNION\s+SELECT\b",
        r"--",
        r"\/\*",
        r"\*\/",
        r";\s*(?:DROP|DELETE|UPDATE)",
    ]
    for pattern in patterns:
        text = re.sub(pattern, "[redacted]", text, flags=re.I)
    return text


def _normalize_whitespace(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    return text.strip()
