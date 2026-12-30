"""Structured, secret-safe exception hierarchy for the AI engine."""

import re
from typing import Any, Dict, Optional

from apps.ai_engine.constants import AIErrorCode, AIRequestStatus

_SECRET_PATTERNS = (
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(
        r"(?i)(api[_-]?key|x-goog-api-key|authorization|bearer|token|secret)\s*[:=]\s*([^\s,;\"']+)"
    ),
)


def sanitize_error_message(message: str) -> str:
    """Remove any accidental API keys, bearer tokens, or credentials from error text."""
    if not message:
        return ""
    sanitized = str(message)
    sanitized = _SECRET_PATTERNS[0].sub("[REDACTED_API_KEY]", sanitized)
    sanitized = _SECRET_PATTERNS[1].sub(r"\1=[REDACTED]", sanitized)
    return sanitized


class AIEngineError(Exception):
    """Base structured exception for all MailGenius AI engine failures."""

    code: str = AIErrorCode.PROVIDER_ERROR.value
    http_status: int = 502
    request_status: str = AIRequestStatus.FAILED.value
    retryable: bool = False
    default_message: str = "The AI service could not complete your request."

    def __init__(
        self,
        message: Optional[str] = None,
        *,
        code: Optional[str] = None,
        http_status: Optional[int] = None,
        request_status: Optional[str] = None,
        retryable: Optional[bool] = None,
        retry_after_seconds: Optional[float] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        clean_message = sanitize_error_message(message or self.default_message)
        super().__init__(clean_message)
        self.message = clean_message
        if code is not None:
            self.code = code
        if http_status is not None:
            self.http_status = http_status
        if request_status is not None:
            self.request_status = request_status
        if retryable is not None:
            self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        self.details = details or {}

    def to_safe_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }
        if self.retry_after_seconds is not None:
            payload["retry_after_seconds"] = self.retry_after_seconds
        if self.details:
            payload["details"] = self.details
        return payload


class AIConfigurationError(AIEngineError):
    code = AIErrorCode.NOT_CONFIGURED.value
    http_status = 503
    request_status = AIRequestStatus.FAILED.value
    retryable = False
    default_message = "AI engine is not properly configured on the server."


class AIAuthenticationError(AIEngineError):
    code = AIErrorCode.AUTHENTICATION_FAILED.value
    http_status = 502
    request_status = AIRequestStatus.FAILED.value
    retryable = False
    default_message = "AI provider authentication failed. Verify server credentials."


class AIRateLimitError(AIEngineError):
    code = AIErrorCode.RATE_LIMITED.value
    http_status = 429
    request_status = AIRequestStatus.RATE_LIMITED.value
    retryable = True
    default_message = "AI provider rate limit reached. Please retry shortly."


class AIQuotaExceededError(AIEngineError):
    code = AIErrorCode.QUOTA_EXCEEDED.value
    http_status = 429
    request_status = AIRequestStatus.QUOTA_EXCEEDED.value
    retryable = False
    default_message = "AI provider quota has been exceeded."


class AIUsageLimitError(AIEngineError):
    code = AIErrorCode.USAGE_LIMIT_EXCEEDED.value
    http_status = 429
    request_status = AIRequestStatus.QUOTA_EXCEEDED.value
    retryable = False
    default_message = "Your account has reached its configured AI usage limit."


class AIModelUnavailableError(AIEngineError):
    code = AIErrorCode.MODEL_UNAVAILABLE.value
    http_status = 503
    request_status = AIRequestStatus.FAILED.value
    retryable = False
    default_message = "The configured AI model is unavailable."


class AITimeoutError(AIEngineError):
    code = AIErrorCode.TIMEOUT.value
    http_status = 504
    request_status = AIRequestStatus.TIMED_OUT.value
    retryable = True
    default_message = "The AI provider request timed out. Please try again."


class AINetworkError(AIEngineError):
    code = AIErrorCode.NETWORK_ERROR.value
    http_status = 503
    request_status = AIRequestStatus.FAILED.value
    retryable = True
    default_message = "Unable to reach the AI provider due to a network error."


class AIValidationError(AIEngineError):
    code = AIErrorCode.INVALID_INPUT.value
    http_status = 400
    request_status = AIRequestStatus.VALIDATION_ERROR.value
    retryable = False
    default_message = "AI request input validation failed."


class AIResponseFormatError(AIEngineError):
    code = AIErrorCode.INVALID_RESPONSE.value
    http_status = 502
    request_status = AIRequestStatus.FAILED.value
    retryable = False
    default_message = "The AI provider returned an unexpected or malformed response."


class AIProviderError(AIEngineError):
    code = AIErrorCode.PROVIDER_ERROR.value
    http_status = 502
    request_status = AIRequestStatus.FAILED.value
    retryable = False
    default_message = "The AI provider returned an unexpected error."


# Backward-compatible exception aliases
AIUsageLimitExceededError = AIUsageLimitError
AIProviderTimeoutError = AITimeoutError
