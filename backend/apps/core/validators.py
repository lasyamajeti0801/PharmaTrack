"""Security input validation helpers preventing XSS and unsafe identifiers."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

HTML_TAG_PATTERN = re.compile(r"<\s*/?\s*[a-zA-Z][^>]*>")
DANGEROUS_URI_PATTERN = re.compile(r"(javascript:|data:text/html)", re.IGNORECASE)


def validate_no_html_tags(value: str) -> str:
    """Reject strings containing HTML/script tags or dangerous URI schemes."""
    if HTML_TAG_PATTERN.search(value) or DANGEROUS_URI_PATTERN.search(value):
        raise ValidationError("HTML tags or script payloads are not permitted in this field.")
    return value.strip()


def validate_clean_code(value: str, field_name: str = "code") -> str:
    """Validate alphanumeric/hyphen/underscore enterprise codes."""
    cleaned = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{1,63}", cleaned):
        raise ValidationError(
            f"{field_name} must start with an alphanumeric character and use only "
            "A-Z, 0-9, ., _, -."
        )
    return cleaned
