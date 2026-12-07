"""Typed domain exceptions for Phase 14 Google OAuth 2.0 and token management."""


class GoogleIntegrationError(Exception):
    """Base exception carrying a safe machine-readable code and HTTP status."""

    def __init__(self, message, *, code="google_integration_error", status_code=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class GoogleOAuthNotConfiguredError(GoogleIntegrationError):
    """Raised when required Google OAuth environment variables are missing or disabled."""

    def __init__(
        self,
        message="Google OAuth is not configured on this server.",
        *,
        code="google_oauth_not_configured",
    ):
        super().__init__(message, code=code, status_code=503)


class GoogleTokenEncryptionConfigError(GoogleIntegrationError):
    """Raised when token encryption keys or cryptography support are missing/invalid."""

    def __init__(
        self,
        message="Google token encryption is not properly configured on this server.",
        *,
        code="google_encryption_not_configured",
    ):
        super().__init__(message, code=code, status_code=503)


class GoogleOAuthStateError(GoogleIntegrationError):
    """Raised on invalid, expired, replayed, or user-mismatched OAuth state."""

    def __init__(
        self,
        message="Your Google authorization session is invalid or has expired. Please try again.",
        *,
        code="invalid_oauth_state",
        status_code=400,
    ):
        super().__init__(message, code=code, status_code=status_code)


class GoogleOAuthConsentDeniedError(GoogleIntegrationError):
    """Raised when the user cancels or denies consent on Google's authorization screen."""

    def __init__(
        self,
        message="Google authorization was cancelled. No account was linked.",
        *,
        code="access_denied",
    ):
        super().__init__(message, code=code, status_code=400)


class GoogleOAuthExchangeError(GoogleIntegrationError):
    """Raised when exchanging the authorization code with Google fails."""

    def __init__(
        self,
        message="Unable to complete Google authorization. Please try connecting again.",
        *,
        code="token_exchange_failed",
        status_code=502,
    ):
        super().__init__(message, code=code, status_code=status_code)


class GoogleIdentityVerificationError(GoogleIntegrationError):
    """Raised when Google ID token signature, issuer, audience, expiry, or email fails."""

    def __init__(
        self,
        message="Google account identity verification failed. Please try again.",
        *,
        code="identity_verification_failed",
        status_code=400,
    ):
        super().__init__(message, code=code, status_code=status_code)


class GoogleAccountConflictError(GoogleIntegrationError):
    """Raised when a verified Google subject ID is already linked to another user."""

    def __init__(
        self,
        message="This Google account cannot be linked to your MailGenius AI account.",
        *,
        code="google_account_already_linked",
    ):
        super().__init__(message, code=code, status_code=409)


class GoogleTokenRevokedError(GoogleIntegrationError):
    """Raised when Google rejects a refresh token as expired or revoked."""

    def __init__(
        self,
        message="Your Google connection has expired or been revoked. Please reconnect.",
        *,
        code="reauthorization_required",
    ):
        super().__init__(message, code=code, status_code=401)
