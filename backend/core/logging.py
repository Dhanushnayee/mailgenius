"""Centralized logging filters for secret/PII redaction and request correlation."""

import logging
import re

from core.middleware import get_current_request_id

_REDACTED = "[REDACTED]"

_SENSITIVE_KEY_PATTERN = re.compile(
    r"(?i)\b("
    r"password|passwd|pwd|current_password|new_password|secret|client_secret|google_client_secret|"
    r"django_secret_key|jwt_signing_key|google_token_encryption_key|encryption_key|"
    r"access_token|refresh_token|encrypted_refresh_token|id_token|reset_token|confirmation_token|"
    r"csrf_token|token|authorization|cookie|authorization_code|oauth_state|"
    r"otp|otp_code|verification_code|api_key|x-goog-api-key|resend_api_key|email_host_password|"
    r"gemini_api_key|database_url|db_password|"
    r"body_html|body_text|extracted_text|raw_mime|base64_raw|attachment_bytes|bcc_recipients|bcc_metadata|bcc_emails|"
    r"resume_text|document_text|transcript|raw_audio|audio_bytes|job_description_text|"
    r"celery_broker_url|celery_result_backend|"
    r"stripe_secret_key|stripe_webhook_secret|stripe_signature|card_number|cvv"
    r")\b(\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;&]+)"
)

_OAUTH_QUERY_PARAM_PATTERN = re.compile(r"(?i)([?&](?:code|state|id_token|access_token|refresh_token)=)([^&\s]+)")

_DSN_PASSWORD_PATTERN = re.compile(r"(?i)(postgres(?:ql)?://[^:/\s]+:)([^@\s]+)(@)")
_BEARER_PATTERN = re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9\-._~+/]+=*")
_GOOGLE_API_KEY_PATTERN = re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b")
_STRIPE_SECRET_PATTERN = re.compile(r"\b(?:sk_live|sk_test|rk_live|rk_test|whsec)_[0-9A-Za-z]{12,}\b")


def redact_sensitive_text(text):
    """Mask sensitive tokens, credentials, Google/Stripe keys, OAuth query params, and DSN passwords."""
    if not isinstance(text, str) or not text:
        return text
    cleaned = _DSN_PASSWORD_PATTERN.sub(rf"\1{_REDACTED}\3", text)
    cleaned = _BEARER_PATTERN.sub(rf"\1{_REDACTED}", cleaned)
    cleaned = _GOOGLE_API_KEY_PATTERN.sub(_REDACTED, cleaned)
    cleaned = _STRIPE_SECRET_PATTERN.sub(_REDACTED, cleaned)
    cleaned = _OAUTH_QUERY_PARAM_PATTERN.sub(rf"\1{_REDACTED}", cleaned)
    cleaned = _SENSITIVE_KEY_PATTERN.sub(rf"\1\2{_REDACTED}", cleaned)
    return cleaned


class SensitiveDataFilter(logging.Filter):
    """Redacts secrets and sensitive payloads before emitting log records."""

    def filter(self, record):
        if record.args:
            try:
                rendered = record.getMessage()
            except (TypeError, ValueError):
                if isinstance(record.msg, str):
                    record.msg = redact_sensitive_text(record.msg)
                if isinstance(record.args, dict):
                    record.args = {
                        key: _REDACTED
                        if _SENSITIVE_KEY_PATTERN.search(f"{key}=x")
                        else redact_sensitive_text(val)
                        if isinstance(val, str)
                        else val
                        for key, val in record.args.items()
                    }
                elif isinstance(record.args, tuple):
                    record.args = tuple(
                        redact_sensitive_text(arg) if isinstance(arg, str) else arg
                        for arg in record.args
                    )
            else:
                record.msg = redact_sensitive_text(rendered)
                record.args = ()
        elif isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)

        if isinstance(record.exc_text, str) and record.exc_text:
            record.exc_text = redact_sensitive_text(record.exc_text)
        return True


class RequestContextFilter(logging.Filter):
    """Injects correlation request_id into every log record."""

    def filter(self, record):
        record.request_id = get_current_request_id()
        return True
