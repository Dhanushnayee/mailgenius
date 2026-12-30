"""Pure-Python security and validation helpers for Phase 14 Google OAuth 2.0.

Zero Django imports so all cryptographic state hashing, scope least-privilege rules,
redirect URI validation, ID-token claim verification, and Fernet key validation can be
unit-tested deterministically with Python's standard library.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import time
import uuid
from urllib.parse import urlencode, urlparse

# Official pinned Google OAuth 2.0 / OIDC endpoints (never accept user-supplied endpoints)
GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"

# Trusted Google OIDC issuers
GOOGLE_VALID_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})

# Phase 14 strictly requests identity scopes ONLY (principle of least privilege)
PHASE_14_IDENTITY_SCOPES = ("openid", "email", "profile")

# Phase 15 incremental read-only Gmail scope (strictly read-only; NO modify/compose/send)
GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
PHASE_15_GMAIL_READONLY_SCOPES = ("openid", "email", "profile", GMAIL_READONLY_SCOPE)

# Phase 16 incremental Gmail send scope (minimum permission to send via Gmail API)
# Note: Read-only Gmail drafts from Phase 15 remain read-only, so gmail.compose is NOT requested.
GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
PHASE_16_GMAIL_SEND_SCOPES = ("openid", "email", "profile", GMAIL_SEND_SCOPE)
PHASE_16_GMAIL_COMBINED_SCOPES = (
    "openid",
    "email",
    "profile",
    GMAIL_READONLY_SCOPE,
    GMAIL_SEND_SCOPE,
)

# Google returns canonical expanded URLs for email/profile in token responses
_SCOPE_ALIAS_MAP = {
    "openid": "openid",
    "email": "email",
    "https://www.googleapis.com/auth/userinfo.email": "email",
    "profile": "profile",
    "https://www.googleapis.com/auth/userinfo.profile": "profile",
}

_PHASE_15_SCOPE_ALIAS_MAP = {
    **_SCOPE_ALIAS_MAP,
    "gmail.readonly": GMAIL_READONLY_SCOPE,
    GMAIL_READONLY_SCOPE: GMAIL_READONLY_SCOPE,
}

_PHASE_16_SCOPE_ALIAS_MAP = {
    **_PHASE_15_SCOPE_ALIAS_MAP,
    "gmail.send": GMAIL_SEND_SCOPE,
    GMAIL_SEND_SCOPE: GMAIL_SEND_SCOPE,
}

# Mailbox scopes explicitly forbidden during Phase 14 account linking
FORBIDDEN_PHASE_14_SCOPES = frozenset(
    {
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.compose",
        "https://www.googleapis.com/auth/gmail.send",
        "https://mail.google.com/",
        "gmail.readonly",
        "gmail.modify",
        "gmail.compose",
        "gmail.send",
        "mail.google.com",
    }
)

# Write/modify/send scopes strictly forbidden during Phase 15 read-only Gmail integration
FORBIDDEN_PHASE_15_SCOPES = frozenset(
    {
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.compose",
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.insert",
        "https://www.googleapis.com/auth/gmail.labels",
        "https://www.googleapis.com/auth/gmail.settings.basic",
        "https://www.googleapis.com/auth/gmail.settings.sharing",
        "https://mail.google.com/",
        "gmail.modify",
        "gmail.compose",
        "gmail.send",
        "gmail.insert",
        "gmail.labels",
        "mail.google.com",
    }
)

# Broad mailbox scopes strictly forbidden during Phase 16 sending (least privilege)
FORBIDDEN_PHASE_16_SCOPES = frozenset(
    {
        "https://www.googleapis.com/auth/gmail.modify",
        "https://www.googleapis.com/auth/gmail.compose",
        "https://www.googleapis.com/auth/gmail.insert",
        "https://www.googleapis.com/auth/gmail.labels",
        "https://www.googleapis.com/auth/gmail.settings.basic",
        "https://www.googleapis.com/auth/gmail.settings.sharing",
        "https://mail.google.com/",
        "gmail.modify",
        "gmail.compose",
        "gmail.insert",
        "gmail.labels",
        "mail.google.com",
    }
)

SCOPE_DESCRIPTIONS = {
    "openid": {
        "scope": "openid",
        "label": "Google Account Identity",
        "description": "Verifies your unique Google account identifier to link your account securely.",
        "category": "identity",
    },
    "email": {
        "scope": "email",
        "label": "Verified Email Address",
        "description": "Displays your verified Google email address on your Connected Accounts page.",
        "category": "identity",
    },
    "profile": {
        "scope": "profile",
        "label": "Basic Profile Information",
        "description": "Displays your Google display name and profile picture in MailGenius AI.",
        "category": "identity",
    },
    GMAIL_READONLY_SCOPE: {
        "scope": GMAIL_READONLY_SCOPE,
        "label": "Gmail Read-Only Access",
        "description": (
            "Reads your Gmail messages, conversation threads, labels, and drafts inside MailGenius AI. "
            "Cannot modify labels, delete messages, or send emails."
        ),
        "category": "gmail_readonly",
    },
    GMAIL_SEND_SCOPE: {
        "scope": GMAIL_SEND_SCOPE,
        "label": "Gmail Send Permission",
        "description": (
            "Allows MailGenius AI to send emails you explicitly review and confirm using your connected Gmail account. "
            "Cannot modify existing mailbox labels, delete messages, or send automatically without your approval."
        ),
        "category": "gmail_send",
    },
}

# Strict allowlist of post-OAuth SPA return paths (zero open redirects)
ALLOWED_RETURN_TARGETS = {
    "settings": "/app/settings/connected-accounts",
    "integrations": "/app/integrations/gmail",
    "apps": "/app/integrations/apps",
    "inbox": "/app/inbox",
    "inbox_sync": "/app/inbox/sync",
    "inbox_drafts": "/app/inbox/drafts",
    "compose": "/app/email/compose",
    "sent": "/app/email/sent",
}

ALLOWED_OAUTH_MODES = frozenset(
    {"connect", "reauthorize", "switch", "authorize_gmail", "authorize_gmail_send"}
)

_LOCAL_DEV_HOSTS = frozenset({"localhost", "127.0.0.1"})
_TRUSTED_GOOGLE_AVATAR_SUFFIXES = (".googleusercontent.com",)
_BASIC_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_MIN_STATE_TTL = 60
_MAX_STATE_TTL = 1800


def parse_fernet_keys(raw_key_config: str) -> list[bytes]:
    """Validate and parse comma-separated URL-safe base64 32-byte Fernet keys.

    Raises ValueError if empty, malformed, or not valid 32-byte Fernet key material.
    """
    if not raw_key_config or not isinstance(raw_key_config, str):
        raise ValueError("GOOGLE_TOKEN_ENCRYPTION_KEY is required.")

    raw_items = [item.strip() for item in raw_key_config.split(",") if item.strip()]
    if not raw_items:
        raise ValueError("GOOGLE_TOKEN_ENCRYPTION_KEY must contain at least one Fernet key.")

    validated: list[bytes] = []
    for item in raw_items:
        encoded = item.encode("ascii", errors="strict")
        try:
            decoded = base64.urlsafe_b64decode(encoded)
        except Exception as exc:
            raise ValueError("Invalid Fernet key encoding in GOOGLE_TOKEN_ENCRYPTION_KEY.") from exc
        if len(decoded) != 32:
            raise ValueError(
                "Each GOOGLE_TOKEN_ENCRYPTION_KEY must decode to exactly 32 bytes (Fernet format)."
            )
        validated.append(encoded)
    return validated


def validate_redirect_uri(redirect_uri: str, *, require_https: bool = False) -> tuple[bool, str | None]:
    """Validate an explicit OAuth redirect URI without wildcards or fragments."""
    if not redirect_uri or not isinstance(redirect_uri, str):
        return False, "GOOGLE_REDIRECT_URI is not configured."

    uri = redirect_uri.strip()
    if "*" in uri:
        return False, "Wildcard redirect URIs are not permitted."

    parsed = urlparse(uri)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return False, "GOOGLE_REDIRECT_URI must be a valid absolute http(s) URL."
    if parsed.fragment or parsed.query:
        return False, "GOOGLE_REDIRECT_URI must not contain query parameters or fragments."

    hostname = (parsed.hostname or "").lower()
    if require_https and parsed.scheme != "https":
        return False, "GOOGLE_REDIRECT_URI must use HTTPS in production."
    if parsed.scheme == "http" and hostname not in _LOCAL_DEV_HOSTS:
        return False, "Non-HTTPS redirect URIs are only permitted for localhost development."

    return True, None


def validate_google_oauth_config(
    *,
    enabled: bool,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    encryption_key: str,
    state_ttl: int = 600,
    is_production: bool = False,
) -> dict:
    """Validate complete backend Google OAuth 2.0 configuration without exposing secrets."""
    issues: list[str] = []
    if not enabled:
        issues.append("GOOGLE_OAUTH_ENABLED is disabled.")
    if not (client_id or "").strip():
        issues.append("GOOGLE_CLIENT_ID is missing.")
    if not (client_secret or "").strip():
        issues.append("GOOGLE_CLIENT_SECRET is missing.")

    uri_ok, uri_error = validate_redirect_uri(redirect_uri, require_https=is_production)
    if not uri_ok and uri_error:
        issues.append(uri_error)

    try:
        parse_fernet_keys(encryption_key)
    except ValueError as exc:
        issues.append(str(exc))

    try:
        ttl_val = int(state_ttl)
        if ttl_val < _MIN_STATE_TTL or ttl_val > _MAX_STATE_TTL:
            issues.append(
                f"GOOGLE_OAUTH_STATE_TTL must be between {_MIN_STATE_TTL} and {_MAX_STATE_TTL} seconds."
            )
    except (TypeError, ValueError):
        issues.append("GOOGLE_OAUTH_STATE_TTL must be a valid integer.")

    return {
        "configured": len(issues) == 0,
        "enabled": bool(enabled),
        "issues": issues,
    }


def normalize_and_validate_phase14_scopes(scopes: list[str] | tuple[str, ...] | str) -> list[str]:
    """Normalize granted/requested scopes and strictly reject mailbox scopes in Phase 14."""
    if isinstance(scopes, str):
        raw_scopes = [item.strip() for item in scopes.split() if item.strip()]
    elif isinstance(scopes, list | tuple | set):
        raw_scopes = [str(item).strip() for item in scopes if str(item).strip()]
    else:
        raw_scopes = []

    normalized: list[str] = []
    for raw in raw_scopes:
        lowered = raw.lower()
        if lowered in FORBIDDEN_PHASE_14_SCOPES or "gmail." in lowered or "mail.google.com" in lowered:
            raise ValueError(
                "Gmail mailbox scopes are not permitted in Phase 14. Only identity scopes (openid, email, profile) are allowed."
            )
        canonical = _SCOPE_ALIAS_MAP.get(lowered)
        if canonical and canonical not in normalized:
            normalized.append(canonical)
    return normalized


def normalize_and_validate_phase15_scopes(scopes: list[str] | tuple[str, ...] | str) -> list[str]:
    """Normalize scopes for Phase 15 read-only Gmail authorization and reject write/send scopes."""
    if isinstance(scopes, str):
        raw_scopes = [item.strip() for item in scopes.split() if item.strip()]
    elif isinstance(scopes, list | tuple | set):
        raw_scopes = [str(item).strip() for item in scopes if str(item).strip()]
    else:
        raw_scopes = []

    normalized: list[str] = []
    for raw in raw_scopes:
        lowered = raw.lower()
        if lowered in FORBIDDEN_PHASE_15_SCOPES or "mail.google.com" in lowered:
            raise ValueError(
                "Write, modify, compose, and send Gmail scopes are strictly prohibited in Phase 15."
            )
        if "gmail." in lowered and lowered not in {"gmail.readonly", GMAIL_READONLY_SCOPE}:
            raise ValueError(
                "Only read-only Gmail access (gmail.readonly) is permitted in Phase 15."
            )
        canonical = _PHASE_15_SCOPE_ALIAS_MAP.get(lowered)
        if canonical and canonical not in normalized:
            normalized.append(canonical)
    return normalized


def has_gmail_readonly_scope(granted_scopes: list[str] | tuple[str, ...] | str | None) -> bool:
    """Return True only when the granted scope list explicitly includes gmail.readonly."""
    if not granted_scopes:
        return False
    if isinstance(granted_scopes, str):
        items = [s.strip().lower() for s in granted_scopes.split() if s.strip()]
    else:
        items = [str(s).strip().lower() for s in granted_scopes if str(s).strip()]
    return GMAIL_READONLY_SCOPE in items or "gmail.readonly" in items


def normalize_and_validate_phase16_scopes(scopes: list[str] | tuple[str, ...] | str) -> list[str]:
    """Normalize scopes for Phase 16 Gmail send authorization (permits identity + optional readonly + send).

    Strictly rejects over-broad mailbox scopes such as gmail.modify, gmail.compose, or mail.google.com.
    """
    if isinstance(scopes, str):
        raw_scopes = [item.strip() for item in scopes.split() if item.strip()]
    elif isinstance(scopes, list | tuple | set):
        raw_scopes = [str(item).strip() for item in scopes if str(item).strip()]
    else:
        raw_scopes = []

    allowed_gmail = {
        "gmail.readonly",
        GMAIL_READONLY_SCOPE,
        "gmail.send",
        GMAIL_SEND_SCOPE,
    }
    normalized: list[str] = []
    for raw in raw_scopes:
        lowered = raw.lower()
        if lowered in FORBIDDEN_PHASE_16_SCOPES or "mail.google.com" in lowered:
            raise ValueError(
                "Broad Gmail scopes (modify, compose, full mailbox) are strictly prohibited in Phase 16."
            )
        if "gmail." in lowered and lowered not in allowed_gmail:
            raise ValueError(
                "Only gmail.readonly and gmail.send are permitted in Phase 16."
            )
        canonical = _PHASE_16_SCOPE_ALIAS_MAP.get(lowered)
        if canonical and canonical not in normalized:
            normalized.append(canonical)
    return normalized


def has_gmail_send_scope(granted_scopes: list[str] | tuple[str, ...] | str | None) -> bool:
    """Return True only when the granted scope list explicitly includes gmail.send."""
    if not granted_scopes:
        return False
    if isinstance(granted_scopes, str):
        items = [s.strip().lower() for s in granted_scopes.split() if s.strip()]
    else:
        items = [str(s).strip().lower() for s in granted_scopes if str(s).strip()]
    return GMAIL_SEND_SCOPE in items or "gmail.send" in items


def build_scope_details(granted_scopes: list[str] | tuple[str, ...] | None) -> list[dict]:
    """Return structured, UI-safe metadata for each granted identity or Gmail scope."""
    if not granted_scopes:
        return []
    details: list[dict] = []
    seen: set[str] = set()
    for raw in granted_scopes:
        canonical = _PHASE_16_SCOPE_ALIAS_MAP.get(str(raw).strip().lower(), str(raw).strip().lower())
        if not canonical or canonical in seen:
            continue
        seen.add(canonical)
        meta = SCOPE_DESCRIPTIONS.get(
            canonical,
            {
                "scope": canonical,
                "label": canonical,
                "description": "Authorized Google permission scope.",
                "category": "other",
            },
        )
        details.append(dict(meta))
    return details


def generate_oauth_state_token() -> str:
    """Generate a high-entropy URL-safe cryptographic OAuth state nonce (>=256 bits)."""
    return secrets.token_urlsafe(32)


def hash_oauth_state(raw_state: str, *, signing_secret: str) -> str:
    """Compute an HMAC-SHA256 hex digest of an OAuth state value for database storage."""
    if not raw_state or not signing_secret:
        raise ValueError("Both raw_state and signing_secret are required.")
    return hmac.new(
        signing_secret.encode("utf-8"),
        f"mg-google-oauth-state:{raw_state}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_oauth_state_hash(raw_state: str, expected_hash: str, *, signing_secret: str) -> bool:
    """Constant-time verification of an OAuth state against its stored HMAC digest."""
    if not raw_state or not expected_hash or not signing_secret:
        return False
    computed = hash_oauth_state(raw_state, signing_secret=signing_secret)
    return hmac.compare_digest(computed, expected_hash)


def clamp_state_ttl(raw_ttl: int | str | None, default: int = 600) -> int:
    """Clamp OAuth state TTL safely between 60 and 1800 seconds."""
    try:
        val = int(raw_ttl) if raw_ttl is not None else default
    except (TypeError, ValueError):
        val = default
    return max(_MIN_STATE_TTL, min(val, _MAX_STATE_TTL))


def normalize_oauth_mode(mode: str | None) -> str:
    cleaned = str(mode or "connect").strip().lower()
    return cleaned if cleaned in ALLOWED_OAUTH_MODES else "connect"


def normalize_return_target(target: str | None) -> str:
    cleaned = str(target or "settings").strip().lower()
    return cleaned if cleaned in ALLOWED_RETURN_TARGETS else "settings"


def build_google_authorization_url(
    *,
    client_id: str,
    redirect_uri: str,
    state: str,
    mode: str = "connect",
    login_hint: str | None = None,
    scopes: tuple[str, ...] | list[str] = PHASE_14_IDENTITY_SCOPES,
) -> str:
    """Build the official Google OAuth 2.0 authorization URL.

    - Standard Phase 14 modes (`connect`, `reauthorize`, `switch`) validate identity-only scopes
      unless incremental Gmail scopes are requested or reauthorized.
    - `authorize_gmail` mode validates Phase 15 read-only scopes and strictly blocks write/send scopes.
    - `authorize_gmail_send` mode validates Phase 16 least-privilege `gmail.send` (preserving optional `gmail.readonly`)
      and strictly blocks `gmail.modify`, `gmail.compose`, and `mail.google.com`.
    """
    normalized_mode = normalize_oauth_mode(mode)
    if normalized_mode == "authorize_gmail_send":
        normalized_scopes = normalize_and_validate_phase16_scopes(scopes)
        if not has_gmail_send_scope(normalized_scopes):
            normalized_scopes = list(PHASE_16_GMAIL_SEND_SCOPES)
    elif normalized_mode == "authorize_gmail":
        normalized_scopes = normalize_and_validate_phase15_scopes(scopes)
        if not normalized_scopes:
            normalized_scopes = list(PHASE_15_GMAIL_READONLY_SCOPES)
    elif normalized_mode == "reauthorize" and has_gmail_send_scope(scopes):
        normalized_scopes = normalize_and_validate_phase16_scopes(scopes)
    elif has_gmail_readonly_scope(scopes):
        normalized_scopes = normalize_and_validate_phase15_scopes(scopes)
        if not normalized_scopes:
            normalized_scopes = list(PHASE_15_GMAIL_READONLY_SCOPES)
    else:
        normalized_scopes = normalize_and_validate_phase14_scopes(scopes)
        if not normalized_scopes:
            normalized_scopes = list(PHASE_14_IDENTITY_SCOPES)

    # Use select_account + consent on connect/reauthorize/switch, and consent on incremental Gmail auth
    is_incremental_gmail = normalized_mode in {"authorize_gmail", "authorize_gmail_send"}
    prompt = "consent" if (is_incremental_gmail and login_hint) else "select_account consent"

    params = {
        "client_id": client_id.strip(),
        "redirect_uri": redirect_uri.strip(),
        "response_type": "code",
        "scope": " ".join(normalized_scopes),
        "state": state,
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": prompt,
    }
    if (
        normalized_mode in {"reauthorize", "authorize_gmail", "authorize_gmail_send"}
        and login_hint
        and _BASIC_EMAIL_RE.match(login_hint.strip())
    ):
        params["login_hint"] = login_hint.strip().lower()

    return f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"


def sanitize_google_picture_url(picture_url: str | None) -> str:
    """Allow only HTTPS profile picture URLs hosted on trusted Google avatar domains."""
    if not picture_url or not isinstance(picture_url, str):
        return ""
    cleaned = picture_url.strip()
    if len(cleaned) > 1024:
        return ""
    parsed = urlparse(cleaned)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not hostname:
        return ""
    if not any(hostname.endswith(suffix) for suffix in _TRUSTED_GOOGLE_AVATAR_SUFFIXES):
        return ""
    return cleaned


def validate_google_id_token_claims(
    claims: dict,
    *,
    expected_client_id: str,
    now_timestamp: float | None = None,
    clock_skew_seconds: int = 30,
) -> dict:
    """Validate verified Google ID token claims (iss, aud, exp, sub, email, email_verified)."""
    if not isinstance(claims, dict):
        raise ValueError("Invalid Google identity payload.")

    issuer = str(claims.get("iss") or "").strip()
    if issuer not in GOOGLE_VALID_ISSUERS:
        raise ValueError("Untrusted Google identity token issuer.")

    aud = claims.get("aud")
    expected_aud = (expected_client_id or "").strip()
    if not expected_aud or aud != expected_aud:
        raise ValueError("Google identity token audience mismatch.")

    now_ts = time.time() if now_timestamp is None else float(now_timestamp)
    exp = claims.get("exp")
    if exp is None:
        raise ValueError("Google identity token is missing expiration.")
    try:
        exp_val = float(exp)
    except (TypeError, ValueError) as exc:
        raise ValueError("Google identity token expiration is invalid.") from exc
    if exp_val + clock_skew_seconds < now_ts:
        raise ValueError("Google identity token has expired.")

    subject_id = str(claims.get("sub") or "").strip()
    if not subject_id or len(subject_id) > 255:
        raise ValueError("Google identity token is missing a valid subject identifier.")

    email = str(claims.get("email") or "").strip().lower()
    if not email or len(email) > 254 or not _BASIC_EMAIL_RE.match(email):
        raise ValueError("Google identity token is missing a valid email address.")

    email_verified = claims.get("email_verified")
    if email_verified is not True:
        raise ValueError("Google account email address is not verified.")

    display_name = str(claims.get("name") or "").strip()[:255]
    picture_url = sanitize_google_picture_url(claims.get("picture"))

    return {
        "google_subject_id": subject_id,
        "google_email": email,
        "google_email_verified": True,
        "google_display_name": display_name,
        "google_profile_picture_url": picture_url,
    }


def build_frontend_callback_redirect_url(
    *,
    frontend_base_url: str,
    return_target: str = "settings",
    oauth_status: str = "connected",
    error_code: str | None = None,
    draft_id: str | uuid.UUID | None = None,
) -> str:
    """Build a strict allowlisted frontend redirect URL with safe non-sensitive status params."""
    base = (frontend_base_url or "http://localhost:3000").strip().rstrip("/")
    parsed = urlparse(base)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        base = "http://localhost:3000"

    target_key = normalize_return_target(return_target)
    path = ALLOWED_RETURN_TARGETS[target_key]

    allowed_statuses = {
        "connected",
        "reauthorized",
        "gmail_authorized",
        "gmail_send_authorized",
        "cancelled",
        "error",
    }
    safe_status = oauth_status if oauth_status in allowed_statuses else "error"

    query = {"oauth_status": safe_status}
    if target_key == "compose" and draft_id:
        try:
            validated_uuid = str(uuid.UUID(str(draft_id).strip()))
            query["draft"] = validated_uuid
        except (ValueError, TypeError, AttributeError):
            pass
    if error_code and re.match(r"^[a-z0-9_]{2,64}$", str(error_code)):
        query["oauth_error"] = str(error_code)

    return f"{base}{path}?{urlencode(query)}"
