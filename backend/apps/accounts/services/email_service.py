"""Real transactional email delivery service supporting Gmail SMTP (primary) and Resend SDK.

Supports:
  - 'smtp'         : Django SMTP backend (`django.core.mail.backends.smtp.EmailBackend`) via
                     `send_mail(..., fail_silently=False)` with explicit credential/TLS validation
                     and sanitized error handling (recommended for Gmail SMTP).
  - 'resend'       : Official Resend Python SDK (`resend.Emails.send`) with timeout,
                     idempotency keys, verified response ID checks, and safe error handling.
  - 'django_test'  : Strictly restricted to automated tests using Django's locmem backend.
  - 'unconfigured' : Fail-closed default raising EmailProviderNotConfiguredError.

Security guarantees:
  - Never hardcodes API keys, SMTP App Passwords, or credentials.
  - Never prints SMTP passwords, API keys, OTP codes, or password reset tokens to stdout or logs.
  - Never silently falls back to Django ConsoleEmailBackend or claims fake delivery.
  - Explicitly enforces SMTP backend when EMAIL_PROVIDER='smtp' (never initializes Resend).
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import importlib
import logging
import re
import smtplib
import socket
import threading
from urllib.parse import urlencode

try:
    from django.conf import settings
    from django.core.mail import EmailMultiAlternatives, get_connection, send_mail
except ImportError:  # pragma: no cover - allows isolated pure-Python unit tests without Django
    settings = None  # type: ignore[assignment]
    EmailMultiAlternatives = None  # type: ignore[assignment]
    get_connection = None  # type: ignore[assignment]
    send_mail = None  # type: ignore[assignment]

logger = logging.getLogger("mailgenius.accounts.email")

SMTP_EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
_RESEND_CLIENT_LOCK = threading.Lock()
_BASIC_EMAIL_RE = re.compile(r"^[^@\s\r\n]+@[^@\s\r\n]+\.[^@\s\r\n]+$")
_SENDER_ADDR_RE = re.compile(r"<([^<>\s\r\n]+)>")


@dataclass(frozen=True)
class EmailDispatchResult:
    """Safe operational dispatch receipt (never contains OTPs or provider secrets)."""

    provider: str
    message_id: str = ""
    accepted: bool = True


class EmailDeliveryError(Exception):
    """Raised when transactional email delivery fails or cannot be confirmed."""

    def __init__(self, message: str, *, code: str = "EMAIL_DELIVERY_FAILED"):
        super().__init__(message)
        self.code = code


class EmailProviderNotConfiguredError(EmailDeliveryError):
    """Raised when no real email provider credentials or SDK are configured."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "EMAIL_PROVIDER_NOT_CONFIGURED",
    ):
        super().__init__(message, code=code)


def _get_setting(name: str, default=None):
    if settings is None:
        return default
    return getattr(settings, name, default)


def _validate_recipient_address(recipient: str) -> str:
    cleaned = str(recipient or "").strip()
    if not cleaned or "\r" in cleaned or "\n" in cleaned or not _BASIC_EMAIL_RE.match(cleaned):
        raise EmailDeliveryError(
            "Recipient email address is invalid.",
            code="EMAIL_RECIPIENT_INVALID",
        )
    return cleaned


def _validate_sender_address(from_email: str) -> str:
    cleaned = str(from_email or "").strip()
    if not cleaned or "\r" in cleaned or "\n" in cleaned:
        raise EmailProviderNotConfiguredError(
            "RESEND_FROM_EMAIL must be configured with a valid sender address."
        )
    match = _SENDER_ADDR_RE.search(cleaned)
    candidate_addr = match.group(1) if match else cleaned
    if not _BASIC_EMAIL_RE.match(candidate_addr):
        raise EmailDeliveryError(
            "Configured sender email address format is invalid.",
            code="EMAIL_SENDER_DOMAIN_INVALID",
        )
    return cleaned


def _extract_resend_email_id(response) -> str:
    """Verify Resend returned a real accepted email ID before reporting acceptance."""
    if isinstance(response, dict):
        raw_id = response.get("id")
    else:
        raw_id = getattr(response, "id", None)
    cleaned_id = str(raw_id or "").strip()
    if not cleaned_id:
        raise EmailDeliveryError(
            "Email provider did not confirm message acceptance. Please try again shortly.",
            code="EMAIL_DELIVERY_UNCONFIRMED",
        )
    return cleaned_id[:128]


def _classify_resend_exception(exc: Exception) -> EmailDeliveryError:
    """Convert Resend SDK / network exceptions into safe domain errors without leaking secrets."""
    exc_name = exc.__class__.__name__
    raw_msg = str(exc or "").lower()
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    try:
        numeric_status = int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        numeric_status = None

    if exc_name == "MissingApiKeyError":
        logger.error("Resend SDK reported missing API key")
        return EmailProviderNotConfiguredError(
            "Resend API key is not configured on the server. Set RESEND_API_KEY in backend/.env."
        )

    if isinstance(exc, (TimeoutError, socket.timeout)) or "timeout" in exc_name.lower() or "timed out" in raw_msg:
        logger.error("Resend email delivery timed out (error_type=%s)", exc_name)
        return EmailDeliveryError(
            "Email delivery timed out before confirmation. Please try again shortly.",
            code="EMAIL_DELIVERY_TIMEOUT",
        )

    if isinstance(exc, ConnectionError) or "connection" in exc_name.lower():
        logger.error("Resend API connection error (error_type=%s)", exc_name)
        return EmailDeliveryError(
            "Unable to reach the email delivery service right now. Please try again shortly.",
            code="EMAIL_DELIVERY_FAILED",
        )

    if exc_name == "RateLimitError" or numeric_status == 429:
        logger.warning("Resend API rate limit reached (status=%s)", numeric_status or 429)
        return EmailDeliveryError(
            "Email delivery is temporarily rate-limited. Please wait a moment and try again.",
            code="EMAIL_PROVIDER_RATE_LIMITED",
        )

    if numeric_status in (401, 403) or "api key is invalid" in raw_msg or "unauthorized" in raw_msg:
        if "domain" in raw_msg or "not verified" in raw_msg or "testing emails" in raw_msg:
            logger.error("Resend rejected unverified sender domain (status=%s)", numeric_status)
            return EmailDeliveryError(
                "The configured sender domain is not verified with Resend. "
                "Verify your sending domain and update RESEND_FROM_EMAIL.",
                code="EMAIL_SENDER_DOMAIN_INVALID",
            )
        logger.error("Resend API authentication error (status=%s)", numeric_status)
        return EmailDeliveryError(
            "Email provider authentication failed. Verify RESEND_API_KEY on the server.",
            code="EMAIL_PROVIDER_AUTH_ERROR",
        )

    if exc_name in {"ValidationError", "MissingRequiredFieldsError", "InvalidAttachmentError"} or numeric_status in (400, 422):
        if "domain" in raw_msg or "from" in raw_msg or "verify a domain" in raw_msg:
            logger.error("Resend sender domain validation error (status=%s)", numeric_status)
            return EmailDeliveryError(
                "Email delivery failed because the sender domain is invalid or unverified.",
                code="EMAIL_SENDER_DOMAIN_INVALID",
            )
        if "to" in raw_msg or "recipient" in raw_msg or "email" in raw_msg:
            logger.warning("Resend recipient validation error (status=%s)", numeric_status)
            return EmailDeliveryError(
                "The recipient email address could not be accepted by the email provider.",
                code="EMAIL_RECIPIENT_INVALID",
            )
        logger.error("Resend validation error (status=%s, error_type=%s)", numeric_status, exc_name)
        return EmailDeliveryError(
            "The email delivery request could not be validated by the provider.",
            code="EMAIL_DELIVERY_FAILED",
        )

    logger.error(
        "Resend email delivery failed (error_type=%s, status=%s)",
        exc_name,
        numeric_status,
    )
    return EmailDeliveryError(
        "We could not deliver the verification email right now. Please try again shortly.",
        code="EMAIL_DELIVERY_FAILED",
    )


def _configure_resend_timeout(resend_module, timeout_seconds: int) -> None:
    """Apply a safe request timeout to the Resend SDK default HTTP client when supported."""
    client = getattr(resend_module, "default_http_client", None)
    if client is not None and hasattr(client, "timeout"):
        try:
            client.timeout = timeout_seconds
            return
        except Exception:
            pass

    requests_client_cls = getattr(resend_module, "RequestsClient", None)
    if callable(requests_client_cls):
        try:
            resend_module.default_http_client = requests_client_cls(timeout=timeout_seconds)
        except TypeError:
            pass


def _send_via_resend(
    *,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str,
    idempotency_key: str | None = None,
    resend_module=None,
) -> EmailDispatchResult:
    """Send transactional email via the official Resend Python SDK and verify response ID."""
    api_key = str(_get_setting("RESEND_API_KEY", "") or "").strip()
    from_email = (
        str(_get_setting("RESEND_FROM_EMAIL", "") or "").strip()
        or str(_get_setting("DEFAULT_FROM_EMAIL", "") or "").strip()
    )
    if not api_key:
        raise EmailProviderNotConfiguredError(
            "RESEND_API_KEY is not configured on the server. "
            "Set RESEND_API_KEY and RESEND_FROM_EMAIL in backend/.env."
        )
    if not from_email:
        raise EmailProviderNotConfiguredError(
            "RESEND_FROM_EMAIL is not configured on the server. "
            "Set RESEND_FROM_EMAIL to an address on your verified Resend domain."
        )

    clean_recipient = _validate_recipient_address(recipient)
    clean_sender = _validate_sender_address(from_email)
    timeout_seconds = max(
        3,
        int(_get_setting("RESEND_TIMEOUT_SECONDS", _get_setting("EMAIL_TIMEOUT", 10)) or 10),
    )

    if resend_module is None:
        try:
            resend_module = importlib.import_module("resend")
        except ImportError as exc:
            logger.error("Official resend Python SDK is not installed")
            raise EmailProviderNotConfiguredError(
                "The Resend Python SDK is not installed on the server. Run `pip install resend`."
            ) from exc

    params = {
        "from": clean_sender,
        "to": [clean_recipient],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    send_options = {"idempotency_key": idempotency_key} if idempotency_key else None

    try:
        with _RESEND_CLIENT_LOCK:
            resend_module.api_key = api_key
            _configure_resend_timeout(resend_module, timeout_seconds)
            emails_api = getattr(resend_module, "Emails", None)
            if emails_api is None or not callable(getattr(emails_api, "send", None)):
                raise EmailProviderNotConfiguredError(
                    "Installed resend package does not expose resend.Emails.send."
                )
            if send_options is not None:
                try:
                    response = emails_api.send(params, options=send_options)
                except TypeError:
                    # Compatible with Resend SDK versions accepting (params, options) positional or params-only
                    try:
                        response = emails_api.send(params, send_options)
                    except TypeError:
                        response = emails_api.send(params)
            else:
                response = emails_api.send(params)
    except EmailDeliveryError:
        raise
    except Exception as exc:
        raise _classify_resend_exception(exc) from exc

    message_id = _extract_resend_email_id(response)
    logger.info("Resend accepted transactional email request (provider_message_id=%s)", message_id)
    return EmailDispatchResult(provider="resend", message_id=message_id, accepted=True)


def _classify_smtp_exception(exc: Exception) -> EmailDeliveryError:
    """Convert SMTP / network exceptions into safe domain errors without leaking credentials."""
    exc_name = exc.__class__.__name__
    raw_msg = str(exc or "").lower()

    if isinstance(exc, smtplib.SMTPAuthenticationError):
        smtp_code = getattr(exc, "smtp_code", None)
        logger.error(
            "SMTP authentication failed (error_type=%s, smtp_code=%s)",
            exc_name,
            smtp_code,
        )
        return EmailDeliveryError(
            "Email delivery authentication failed. Please contact the administrator or try again later.",
            code="EMAIL_PROVIDER_AUTH_ERROR",
        )

    if (
        isinstance(exc, (TimeoutError, socket.timeout))
        or "timeout" in exc_name.lower()
        or "timed out" in raw_msg
    ):
        logger.error("SMTP email delivery timed out (error_type=%s)", exc_name)
        return EmailDeliveryError(
            "Email delivery timed out before confirmation. Please try again shortly.",
            code="EMAIL_DELIVERY_TIMEOUT",
        )

    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        logger.warning("SMTP server rejected recipient address (error_type=%s)", exc_name)
        return EmailDeliveryError(
            "The recipient email address could not be accepted by the mail server.",
            code="EMAIL_RECIPIENT_INVALID",
        )

    if isinstance(exc, smtplib.SMTPSenderRefused):
        smtp_code = getattr(exc, "smtp_code", None)
        logger.error(
            "SMTP server rejected sender address (error_type=%s, smtp_code=%s)",
            exc_name,
            smtp_code,
        )
        return EmailDeliveryError(
            "Email delivery failed because the configured sender address was rejected.",
            code="EMAIL_SENDER_DOMAIN_INVALID",
        )

    if isinstance(
        exc,
        (
            smtplib.SMTPConnectError,
            smtplib.SMTPServerDisconnected,
            ConnectionError,
            OSError,
        ),
    ):
        logger.error("SMTP connection failed (error_type=%s)", exc_name)
        return EmailDeliveryError(
            "Unable to reach the email delivery server right now. Please try again shortly.",
            code="EMAIL_DELIVERY_FAILED",
        )

    logger.error("SMTP email delivery failed (error_type=%s)", exc_name)
    return EmailDeliveryError(
        "We could not deliver the verification email right now. Please try again shortly.",
        code="EMAIL_DELIVERY_FAILED",
    )


def _send_via_smtp(*, recipient, subject, text_body, html_body) -> EmailDispatchResult:
    """Send transactional email via Django's SMTP backend (`fail_silently=False`)."""
    configured_backend = str(
        _get_setting("EMAIL_BACKEND", SMTP_EMAIL_BACKEND) or SMTP_EMAIL_BACKEND
    ).strip()
    if "console" in configured_backend.lower() or "dummy" in configured_backend.lower():
        logger.error(
            "Refusing to send SMTP email because EMAIL_BACKEND points to a non-SMTP backend (%s)",
            configured_backend,
        )
        raise EmailProviderNotConfiguredError(
            "EMAIL_BACKEND must be 'django.core.mail.backends.smtp.EmailBackend' when EMAIL_PROVIDER='smtp'."
        )

    host = str(_get_setting("EMAIL_HOST", "") or "").strip()
    port = int(_get_setting("EMAIL_PORT", 587) or 587)
    username = str(_get_setting("EMAIL_HOST_USER", "") or "").strip()
    password = str(_get_setting("EMAIL_HOST_PASSWORD", "") or "").strip()
    use_tls = bool(_get_setting("EMAIL_USE_TLS", True))
    use_ssl = bool(_get_setting("EMAIL_USE_SSL", False))
    timeout = max(3, int(_get_setting("EMAIL_TIMEOUT", 20) or 20))
    from_email = str(_get_setting("DEFAULT_FROM_EMAIL", "") or "").strip() or username

    if use_tls and use_ssl:
        logger.error("Invalid SMTP TLS/SSL configuration: both EMAIL_USE_TLS and EMAIL_USE_SSL are True")
        raise EmailProviderNotConfiguredError(
            "EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be True. "
            "For Gmail SMTP on port 587, use EMAIL_USE_TLS=True and EMAIL_USE_SSL=False."
        )

    if not host or not from_email:
        logger.error("SMTP email provider missing EMAIL_HOST or DEFAULT_FROM_EMAIL")
        raise EmailProviderNotConfiguredError(
            "SMTP email provider requires EMAIL_HOST and DEFAULT_FROM_EMAIL (or EMAIL_HOST_USER)."
        )

    requires_auth = host.lower() in {"smtp.gmail.com", "smtp.googlemail.com"} or bool(username) or bool(password)
    if requires_auth and (not username or not password):
        logger.error(
            "SMTP email provider missing authentication credentials (host=%s, has_user=%s, has_password=%s)",
            host,
            bool(username),
            bool(password),
        )
        raise EmailProviderNotConfiguredError(
            "Gmail SMTP delivery requires EMAIL_HOST_USER and EMAIL_HOST_PASSWORD (App Password) in backend/.env."
        )

    clean_recipient = _validate_recipient_address(recipient)
    clean_sender = _validate_sender_address(from_email)

    if get_connection is None or send_mail is None:
        raise EmailProviderNotConfiguredError(
            "Django mail backend is unavailable in this runtime environment."
        )

    connection = get_connection(
        backend=SMTP_EMAIL_BACKEND,
        host=host,
        port=port,
        username=username or None,
        password=password or None,
        use_tls=use_tls,
        use_ssl=use_ssl,
        timeout=timeout,
        fail_silently=False,
    )

    try:
        sent_count = send_mail(
            subject=subject,
            message=text_body,
            from_email=clean_sender,
            recipient_list=[clean_recipient],
            fail_silently=False,
            connection=connection,
            html_message=html_body,
        )
    except EmailDeliveryError:
        raise
    except Exception as exc:
        raise _classify_smtp_exception(exc) from exc

    if not sent_count or sent_count < 1:
        logger.error("SMTP provider returned zero accepted messages (host=%s, port=%s)", host, port)
        raise EmailDeliveryError(
            "SMTP provider did not accept the message for delivery.",
            code="EMAIL_DELIVERY_UNCONFIRMED",
        )

    logger.info("SMTP accepted transactional email request (host=%s, port=%s)", host, port)
    return EmailDispatchResult(provider="smtp", message_id="", accepted=True)


def _send_via_django_test_backend(*, recipient, subject, text_body, html_body) -> EmailDispatchResult:
    backend_path = _get_setting("EMAIL_BACKEND", "")
    if backend_path != "django.core.mail.backends.locmem.EmailBackend":
        raise EmailProviderNotConfiguredError(
            "django_test email provider is strictly restricted to automated test runs."
        )

    clean_recipient = _validate_recipient_address(recipient)
    from_email = _get_setting("DEFAULT_FROM_EMAIL", "") or "no-reply@mailgenius.test"
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=from_email,
        to=[clean_recipient],
    )
    message.attach_alternative(html_body, "text/html")
    message.send(fail_silently=False)
    return EmailDispatchResult(provider="django_test", message_id="django-test-locmem", accepted=True)


def send_transactional_email(
    *,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str,
    idempotency_key: str | None = None,
) -> EmailDispatchResult:
    """Dispatch a transactional email through the configured provider (SMTP prioritized when selected)."""
    provider = str(_get_setting("EMAIL_PROVIDER", "unconfigured") or "unconfigured").strip().lower()

    if provider == "smtp":
        return _send_via_smtp(
            recipient=recipient,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
    if provider == "resend":
        return _send_via_resend(
            recipient=recipient,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            idempotency_key=idempotency_key,
        )
    if provider == "django_test":
        return _send_via_django_test_backend(
            recipient=recipient,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )

    logger.warning("Transactional email attempted while EMAIL_PROVIDER=%s", provider or "empty")
    raise EmailProviderNotConfiguredError(
        "Email delivery is not configured on the server. "
        "Set EMAIL_PROVIDER='smtp' with Gmail SMTP credentials (or configure EMAIL_PROVIDER='resend')."
    )


def _render_branded_email_shell(*, app_name: str, badge_text: str, heading: str, body_html: str) -> str:
    """Wrap email content in a responsive, Gmail-safe MailGenius AI branded HTML layout."""
    safe_app = html.escape(app_name)
    safe_badge = html.escape(badge_text)
    safe_heading = html.escape(heading)
    return (
        "<!DOCTYPE html>"
        "<html lang='en'>"
        "<head>"
        "<meta charset='utf-8' />"
        "<meta name='viewport' content='width=device-width,initial-scale=1.0' />"
        f"<title>{safe_heading}</title>"
        "</head>"
        "<body style='margin:0;padding:0;background-color:#0b1120;"
        "font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Helvetica,Arial,sans-serif;"
        "color:#0f172a;-webkit-font-smoothing:antialiased;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' "
        "style='background-color:#0b1120;padding:32px 16px;'>"
        "<tr><td align='center'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0' "
        "style='max-width:560px;background-color:#ffffff;border-radius:14px;"
        "overflow:hidden;border:1px solid #1e293b;'>"
        # Header banner
        "<tr><td style='background-color:#0f172a;padding:24px 28px;border-bottom:1px solid #1e293b;'>"
        "<table role='presentation' width='100%' cellpadding='0' cellspacing='0'><tr>"
        f"<td style='font-size:18px;font-weight:700;color:#f8fafc;letter-spacing:-0.01em;'>{safe_app}</td>"
        "<td align='right'>"
        "<span style='display:inline-block;padding:4px 10px;border-radius:999px;"
        "background-color:#1e293b;color:#93c5fd;font-size:11px;font-weight:600;"
        f"letter-spacing:0.04em;text-transform:uppercase;'>{safe_badge}</span>"
        "</td></tr></table>"
        "</td></tr>"
        # Content body
        "<tr><td style='padding:28px 28px 24px;'>"
        f"<h1 style='margin:0 0 14px;font-size:22px;line-height:1.3;font-weight:700;color:#0f172a;'>"
        f"{safe_heading}</h1>"
        f"{body_html}"
        "</td></tr>"
        # Footer
        "<tr><td style='padding:16px 28px 22px;background-color:#f8fafc;border-top:1px solid #e2e8f0;'>"
        f"<p style='margin:0;font-size:12px;line-height:1.5;color:#64748b;'>"
        f"This is an automated security email from {safe_app}. Please do not reply directly to this message."
        "</p>"
        "</td></tr>"
        "</table>"
        "</td></tr>"
        "</table>"
        "</body></html>"
    )


def build_verification_otp_email(
    *,
    full_name: str,
    otp_code: str,
    expiry_minutes: int,
    app_name: str | None = None,
) -> tuple[str, str, str]:
    """Build (subject, text_body, html_body) for six-digit email verification OTP."""
    resolved_app = app_name or str(_get_setting("APP_DISPLAY_NAME", "MailGenius AI") or "MailGenius AI")
    display_name = full_name.strip() if full_name and full_name.strip() else "there"
    minutes = max(1, int(expiry_minutes))
    safe_name = html.escape(display_name)
    safe_app = html.escape(resolved_app)
    safe_code = html.escape(str(otp_code))

    subject = f"Verify Your Email – {resolved_app}"
    text_body = (
        f"Hi {display_name},\n\n"
        f"Welcome to {resolved_app}! Please use the six-digit verification code below "
        "to verify your email address and activate your account:\n\n"
        f"    {otp_code}\n\n"
        f"This verification code expires in {minutes} minutes and can only be used once.\n\n"
        "Security warning: Never share this code with anyone. "
        f"{resolved_app} team members will never ask you for your verification code.\n\n"
        f"If you did not request this verification or create a {resolved_app} account, "
        "you can safely ignore this email—no account will be activated without this code.\n"
    )

    body_html = (
        f"<p style='margin:0 0 14px;font-size:15px;line-height:1.6;color:#334155;'>Hi {safe_name},</p>"
        f"<p style='margin:0 0 20px;font-size:14px;line-height:1.6;color:#334155;'>"
        f"Thanks for signing up for <strong>{safe_app}</strong>. Enter the six-digit verification "
        "code below to verify your email address and activate your workspace:</p>"
        "<div style='margin:22px 0;padding:20px 16px;border:1px solid #cbd5e1;border-radius:10px;"
        "background-color:#f8fafc;text-align:center;'>"
        "<div style='font-size:11px;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;"
        "color:#64748b;margin-bottom:8px;'>Your Verification Code</div>"
        "<div style='font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;"
        "font-size:34px;font-weight:800;letter-spacing:0.32em;color:#0f172a;padding-left:0.32em;'>"
        f"{safe_code}</div>"
        f"<div style='margin-top:10px;font-size:12px;color:#475569;'>"
        f"Expires in <strong>{minutes} minutes</strong> &middot; Single-use only</div>"
        "</div>"
        "<div style='margin:18px 0;padding:12px 14px;border-left:3px solid #f59e0b;"
        "background-color:#fffbeb;border-radius:6px;'>"
        "<p style='margin:0;font-size:13px;line-height:1.5;color:#92400e;'>"
        "<strong>Security warning:</strong> Never share this verification code with anyone. "
        f"{safe_app} will never ask for this code by phone, chat, or email.</p>"
        "</div>"
        "<p style='margin:14px 0 0;font-size:13px;line-height:1.6;color:#64748b;'>"
        "If you did not request this verification, you can safely ignore this email. "
        "Your address will not be verified without entering the code above.</p>"
    )
    html_body = _render_branded_email_shell(
        app_name=resolved_app,
        badge_text="Email Verification",
        heading="Verify your email address",
        body_html=body_html,
    )
    return subject, text_body, html_body


def send_verification_otp_email(
    *,
    recipient_email: str,
    full_name: str,
    otp_code: str,
    expiry_minutes: int,
    idempotency_key: str | None = None,
) -> EmailDispatchResult:
    """Send a six-digit email verification OTP via the configured provider without logging OTP."""
    subject, text_body, html_body = build_verification_otp_email(
        full_name=full_name,
        otp_code=otp_code,
        expiry_minutes=expiry_minutes,
    )
    result = send_transactional_email(
        recipient=recipient_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        idempotency_key=idempotency_key,
    )
    logger.info(
        "Verification OTP email accepted by provider (provider=%s, provider_message_id=%s)",
        result.provider,
        result.message_id or "none",
    )
    return result


def build_password_reset_email(
    *,
    recipient_email: str,
    full_name: str,
    reset_token: str,
    expiry_minutes: int,
    app_name: str | None = None,
    frontend_url: str | None = None,
) -> tuple[str, str, str]:
    """Build (subject, text_body, html_body) for single-use password reset email."""
    resolved_app = app_name or str(_get_setting("APP_DISPLAY_NAME", "MailGenius AI") or "MailGenius AI")
    resolved_frontend = (
        frontend_url
        or str(_get_setting("FRONTEND_URL", "http://localhost:3000") or "http://localhost:3000")
    ).rstrip("/")
    query = urlencode({"email": recipient_email, "token": reset_token})
    reset_url = f"{resolved_frontend}/reset-password?{query}"

    display_name = full_name.strip() if full_name and full_name.strip() else "there"
    minutes = max(1, int(expiry_minutes))
    safe_name = html.escape(display_name)
    safe_app = html.escape(resolved_app)
    safe_url = html.escape(reset_url, quote=True)
    safe_token = html.escape(reset_token)

    subject = f"{resolved_app} — Reset your password"
    text_body = (
        f"Hi {display_name},\n\n"
        f"We received a request to reset the password for your {resolved_app} account.\n\n"
        f"Open the link below to choose a new password:\n{reset_url}\n\n"
        f"Or enter this reset token manually on the reset password page:\n{reset_token}\n\n"
        f"This reset token expires in {minutes} minutes and can only be used once.\n"
        "Security warning: Never share this link or token with anyone.\n"
        "If you did not request a password reset, you can safely ignore this email.\n"
    )
    body_html = (
        f"<p style='margin:0 0 14px;font-size:15px;line-height:1.6;color:#334155;'>Hi {safe_name},</p>"
        f"<p style='margin:0 0 18px;font-size:14px;line-height:1.6;color:#334155;'>"
        f"We received a request to reset the password for your <strong>{safe_app}</strong> account. "
        "Existing active sessions will be signed out once your password is updated.</p>"
        f"<p style='margin:20px 0;'><a href='{safe_url}' style='display:inline-block;"
        "padding:11px 22px;background-color:#2563eb;color:#ffffff;text-decoration:none;"
        "border-radius:8px;font-size:14px;font-weight:600;'>Reset password</a></p>"
        "<p style='margin:16px 0 6px;font-size:12px;color:#475569;font-weight:600;'>"
        "Manual reset token:</p>"
        "<div style='padding:12px;border:1px solid #cbd5e1;border-radius:8px;"
        "background-color:#f8fafc;font-family:ui-monospace,monospace;font-size:12px;"
        f"word-break:break-all;color:#0f172a;'>{safe_token}</div>"
        f"<p style='margin:16px 0 0;font-size:13px;line-height:1.5;color:#64748b;'>"
        f"Expires in <strong>{minutes} minutes</strong> and can only be used once. "
        "Never share this token. If you did not request a reset, you may safely ignore this email.</p>"
    )
    html_body = _render_branded_email_shell(
        app_name=resolved_app,
        badge_text="Account Security",
        heading="Reset your password",
        body_html=body_html,
    )
    return subject, text_body, html_body


def send_password_reset_email(
    *,
    recipient_email: str,
    full_name: str,
    reset_token: str,
    expiry_minutes: int,
    idempotency_key: str | None = None,
) -> EmailDispatchResult:
    """Send a password reset link and token without ever logging the reset secret."""
    subject, text_body, html_body = build_password_reset_email(
        recipient_email=recipient_email,
        full_name=full_name,
        reset_token=reset_token,
        expiry_minutes=expiry_minutes,
    )
    result = send_transactional_email(
        recipient=recipient_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        idempotency_key=idempotency_key,
    )
    logger.info(
        "Password reset email accepted by provider (provider=%s, provider_message_id=%s)",
        result.provider,
        result.message_id or "none",
    )
    return result


def build_email_change_otp_email(
    *,
    full_name: str,
    otp_code: str,
    expiry_minutes: int,
    app_name: str | None = None,
) -> tuple[str, str, str]:
    """Build (subject, text_body, html_body) for verified email-change OTP."""
    resolved_app = app_name or str(_get_setting("APP_DISPLAY_NAME", "MailGenius AI") or "MailGenius AI")
    display_name = full_name.strip() if full_name and full_name.strip() else "there"
    minutes = max(1, int(expiry_minutes))
    safe_name = html.escape(display_name)
    safe_app = html.escape(resolved_app)
    safe_code = html.escape(str(otp_code))

    subject = f"{resolved_app} — Confirm your new email address"
    text_body = (
        f"Hi {display_name},\n\n"
        f"Enter the verification code below in your {resolved_app} account settings "
        "to confirm changing your email address:\n\n"
        f"    {otp_code}\n\n"
        f"This code expires in {minutes} minutes and can only be used once.\n"
        "Security warning: Never share this code with anyone.\n"
        "If you did not request this change, ignore this message and secure your account.\n"
    )
    body_html = (
        f"<p style='margin:0 0 14px;font-size:15px;line-height:1.6;color:#334155;'>Hi {safe_name},</p>"
        f"<p style='margin:0 0 18px;font-size:14px;line-height:1.6;color:#334155;'>"
        f"Use the six-digit code below in your <strong>{safe_app}</strong> account settings "
        "to finish updating your email address:</p>"
        "<div style='margin:22px 0;padding:20px 16px;border:1px solid #cbd5e1;border-radius:10px;"
        "background-color:#f8fafc;text-align:center;'>"
        "<div style='font-family:ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace;"
        "font-size:32px;font-weight:800;letter-spacing:0.32em;color:#0f172a;padding-left:0.32em;'>"
        f"{safe_code}</div>"
        f"<div style='margin-top:10px;font-size:12px;color:#475569;'>"
        f"Expires in <strong>{minutes} minutes</strong> &middot; Single-use only</div>"
        "</div>"
        "<p style='margin:14px 0 0;font-size:13px;line-height:1.6;color:#64748b;'>"
        "Never share this code. Your existing email address remains unchanged until this code is verified.</p>"
    )
    html_body = _render_branded_email_shell(
        app_name=resolved_app,
        badge_text="Email Change",
        heading="Confirm your new email address",
        body_html=body_html,
    )
    return subject, text_body, html_body


def send_email_change_otp_email(
    *,
    new_email: str,
    full_name: str,
    otp_code: str,
    expiry_minutes: int,
    idempotency_key: str | None = None,
) -> EmailDispatchResult:
    """Send a six-digit OTP to confirm ownership of a newly requested email address."""
    subject, text_body, html_body = build_email_change_otp_email(
        full_name=full_name,
        otp_code=otp_code,
        expiry_minutes=expiry_minutes,
    )
    result = send_transactional_email(
        recipient=new_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        idempotency_key=idempotency_key,
    )
    logger.info(
        "Email-change OTP accepted by provider (provider=%s, provider_message_id=%s)",
        result.provider,
        result.message_id or "none",
    )
    return result


def send_email_change_security_notice(
    *,
    old_email: str,
    new_email: str,
    full_name: str,
    completed: bool = False,
) -> EmailDispatchResult:
    """Best-effort security alert sent to the previous email address on request or completion."""
    app_name = str(_get_setting("APP_DISPLAY_NAME", "MailGenius AI") or "MailGenius AI")
    display_name = full_name.strip() if full_name and full_name.strip() else "there"
    safe_name = html.escape(display_name)
    safe_app = html.escape(app_name)
    safe_new = html.escape(new_email)

    if completed:
        subject = f"{app_name} — Your email address was changed"
        headline = f"Your {app_name} email address was updated"
        summary_text = (
            f"Your {app_name} account email address has been changed to {new_email}. "
            "If you did not authorize this change, contact support immediately."
        )
        summary_html = (
            f"Your {safe_app} account email address has been changed to "
            f"<strong>{safe_new}</strong>. If you did not authorize this change, "
            "contact support immediately."
        )
    else:
        subject = f"{app_name} — Email change requested"
        headline = f"Email change requested for {app_name}"
        summary_text = (
            f"We received a request to change your {app_name} email address to {new_email}. "
            "No change will take effect until the new email is verified. "
            "If you did not request this, update your password immediately."
        )
        summary_html = (
            f"We received a request to change your {safe_app} email address to "
            f"<strong>{safe_new}</strong>. No change takes effect until verified. "
            "If you did not request this, change your password immediately."
        )

    text_body = f"Hi {display_name},\n\n{summary_text}\n"
    body_html = (
        f"<p style='margin:0 0 14px;font-size:15px;line-height:1.6;color:#334155;'>Hi {safe_name},</p>"
        f"<p style='margin:0;font-size:14px;line-height:1.6;color:#334155;'>{summary_html}</p>"
    )
    html_body = _render_branded_email_shell(
        app_name=app_name,
        badge_text="Security Alert",
        heading=headline,
        body_html=body_html,
    )
    result = send_transactional_email(
        recipient=old_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
    logger.info(
        "Email-change security notice accepted (completed=%s, provider=%s, provider_message_id=%s)",
        completed,
        result.provider,
        result.message_id or "none",
    )
    return result
