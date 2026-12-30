"""Typed domain exceptions for Phase 15 Read-Only Gmail API & synchronization."""


class GmailIntegrationError(Exception):
    """Base exception carrying a safe machine-readable error code and HTTP status."""

    def __init__(self, message, *, code="gmail_integration_error", status_code=400, retryable=False):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.retryable = retryable


class GmailConnectionRequiredError(GmailIntegrationError):
    """Raised when the user has no active Google account connection."""

    def __init__(
        self,
        message="Connect a Google account before accessing Gmail inbox features.",
        *,
        code="gmail_connection_required",
    ):
        super().__init__(message, code=code, status_code=412, retryable=False)


class GmailScopeRequiredError(GmailIntegrationError):
    """Raised when the linked Google account lacks the gmail.readonly permission scope."""

    def __init__(
        self,
        message=(
            "Gmail read-only access has not been authorized yet. "
            "Grant Gmail read-only permission to view and synchronize your inbox."
        ),
        *,
        code="gmail_scope_required",
    ):
        super().__init__(message, code=code, status_code=403, retryable=False)


class GmailReauthorizationRequiredError(GmailIntegrationError):
    """Raised when Google reports credentials were revoked, expired, or lack permission."""

    def __init__(
        self,
        message="Your Gmail authorization expired or was revoked. Please reauthorize your Google account.",
        *,
        code="gmail_reauthorization_required",
    ):
        super().__init__(message, code=code, status_code=401, retryable=False)


class GmailRateLimitError(GmailIntegrationError):
    """Raised when Gmail API quota or per-user rate limits are exceeded."""

    def __init__(
        self,
        message="Gmail API rate limit reached. Synchronization will retry automatically shortly.",
        *,
        code="gmail_rate_limited",
        retry_after=None,
    ):
        super().__init__(message, code=code, status_code=429, retryable=True)
        self.retry_after = retry_after


class GmailHistoryExpiredError(GmailIntegrationError):
    """Raised when Gmail returns HTTP 404 for an outdated/invalid historyId."""

    def __init__(
        self,
        message="Gmail change history expired; a controlled resynchronization is required.",
        *,
        code="gmail_history_expired",
    ):
        super().__init__(message, code=code, status_code=409, retryable=False)


class GmailSyncInProgressError(GmailIntegrationError):
    """Raised when a synchronization job is already running for this Gmail account."""

    def __init__(
        self,
        message="A Gmail synchronization job is already running for this account.",
        *,
        code="gmail_sync_in_progress",
    ):
        super().__init__(message, code=code, status_code=409, retryable=False)


class GmailProviderUnavailableError(GmailIntegrationError):
    """Raised on transient upstream Gmail API 5xx or network timeout errors."""

    def __init__(
        self,
        message="Unable to communicate with Gmail right now. Please try again shortly.",
        *,
        code="gmail_provider_unavailable",
    ):
        super().__init__(message, code=code, status_code=502, retryable=True)


class GmailNotFoundError(GmailIntegrationError):
    """Raised when a requested synchronized Gmail record does not exist for this user."""

    def __init__(self, message="Requested Gmail item was not found.", *, code="gmail_not_found"):
        super().__init__(message, code=code, status_code=404, retryable=False)


class GmailSendScopeRequiredError(GmailIntegrationError):
    """Raised when the linked Google account lacks the incremental gmail.send permission scope."""

    def __init__(
        self,
        message=(
            "Gmail sending permission has not been authorized yet. "
            "Grant Gmail send permission to send emails from your connected account."
        ),
        *,
        code="gmail_send_scope_required",
    ):
        super().__init__(message, code=code, status_code=403, retryable=False)


class GmailSendValidationError(GmailIntegrationError):
    """Raised when outgoing email fields or MIME payload fail strict server-side validation."""

    def __init__(
        self,
        message="Please review the email fields and fix any validation errors before sending.",
        *,
        code="gmail_send_validation_error",
        field_errors: dict | None = None,
    ):
        super().__init__(message, code=code, status_code=400, retryable=False)
        self.field_errors = field_errors or {}


class GmailSendAttachmentError(GmailIntegrationError):
    """Raised when an outgoing attachment fails security, size, MIME, or ownership checks."""

    def __init__(
        self,
        message="Attachment validation failed.",
        *,
        code="gmail_attachment_invalid",
        status_code: int = 400,
        field_errors: dict | None = None,
    ):
        super().__init__(message, code=code, status_code=status_code, retryable=False)
        self.field_errors = field_errors or {}


class GmailSendQuotaError(GmailIntegrationError):
    """Raised when Gmail rejects a send due to daily sending quota or per-user rate limit."""

    def __init__(
        self,
        message=(
            "Your Gmail sending quota or rate limit has been reached. "
            "Your draft has been preserved; wait before trying again."
        ),
        *,
        code="gmail_quota_exceeded",
        retry_after=None,
    ):
        super().__init__(message, code=code, status_code=429, retryable=True)
        self.retry_after = retry_after


class GmailSendAmbiguousError(GmailIntegrationError):
    """Raised when a send request times out or disconnects before Gmail confirms acceptance.

    Callers MUST mark the attempt `unknown` / `pending_confirmation` and NEVER auto-resend.
    """

    def __init__(
        self,
        message=(
            "The connection to Gmail timed out or was interrupted while sending. "
            "Gmail may have already accepted this message. MailGenius AI did not retry automatically "
            "to prevent duplicate emails. Check your status or Gmail Sent folder before sending again."
        ),
        *,
        code="gmail_send_outcome_uncertain",
    ):
        super().__init__(message, code=code, status_code=504, retryable=False)


class GmailSendDuplicateError(GmailIntegrationError):
    """Raised when a duplicate send attempt conflicts with an in-flight request."""

    def __init__(
        self,
        message="This email send request is already being processed.",
        *,
        code="gmail_send_in_progress",
    ):
        super().__init__(message, code=code, status_code=409, retryable=False)


class GmailDraftConflictError(GmailIntegrationError):
    """Raised when a linked draft was edited concurrently after preview/confirmation."""

    def __init__(
        self,
        message=(
            "This draft was updated after you opened the send preview. "
            "Review your latest changes and confirm sending again."
        ),
        *,
        code="draft_changed_during_send",
    ):
        super().__init__(message, code=code, status_code=409, retryable=False)


class GmailSendDisabledError(GmailIntegrationError):
    """Raised when server-side Gmail sending is administratively disabled."""

    def __init__(
        self,
        message="Gmail sending is currently disabled by server configuration.",
        *,
        code="gmail_send_disabled",
    ):
        super().__init__(message, code=code, status_code=503, retryable=False)

