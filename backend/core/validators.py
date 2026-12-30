"""Reusable backend input validators and normalization helpers."""

from django.core.exceptions import ValidationError


def normalize_email_address(email):
    """Normalize an email address consistently by stripping whitespace and lowercasing."""
    if not isinstance(email, str):
        raise ValueError("An email address string is required.")
    normalized = email.strip().lower()
    if not normalized or "@" not in normalized:
        raise ValueError("A valid email address must be provided.")
    local_part, _, domain_part = normalized.partition("@")
    if not local_part or not domain_part or " " in normalized:
        raise ValueError("A valid email address must be provided.")
    return normalized


def validate_no_crlf(value):
    """Reject CR/LF characters to prevent header injection in email metadata fields."""
    if isinstance(value, str) and ("\r" in value or "\n" in value):
        raise ValidationError("Line break characters are not permitted in this field.")


def validate_non_blank(value):
    """Ensure a string contains at least one non-whitespace character."""
    if isinstance(value, str) and not value.strip():
        raise ValidationError("This field may not be blank.")
