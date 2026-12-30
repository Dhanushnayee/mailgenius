"""Custom Django password strength validators for MailGenius AI."""

import re

from django.core.exceptions import ValidationError


class PasswordComplexityValidator:
    """Require at least one uppercase letter, lowercase letter, digit, and symbol."""

    def validate(self, password, user=None):
        errors = []
        if not re.search(r"[A-Z]", password):
            errors.append("Password must include at least one uppercase letter.")
        if not re.search(r"[a-z]", password):
            errors.append("Password must include at least one lowercase letter.")
        if not re.search(r"\d", password):
            errors.append("Password must include at least one digit.")
        if not re.search(r"[^A-Za-z0-9]", password):
            errors.append("Password must include at least one special character.")
        if errors:
            raise ValidationError(errors, code="password_too_weak")

    def get_help_text(self):
        return (
            "Your password must contain at least one uppercase letter, "
            "one lowercase letter, one digit, and one special character."
        )
