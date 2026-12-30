"""Cryptographic secret hashing, JWT issuance/rotation, revocation, and HttpOnly cookies."""

import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.services.account_security_pure import is_user_account_eligible

User = get_user_model()


def generate_numeric_otp(length=6):
    """Generate a cryptographically secure zero-padded numeric OTP string."""
    upper = 10**length
    return f"{secrets.randbelow(upper):0{length}d}"


def generate_reset_token():
    """Generate a 256-bit cryptographically secure URL-safe password reset token."""
    return secrets.token_urlsafe(32)


def generate_salt():
    """Generate a 128-bit random hex salt for per-record HMAC hashing."""
    return secrets.token_hex(16)


def hash_secret(raw_value, salt, *, purpose):
    """Return an HMAC-SHA256 hex digest keyed by Django SECRET_KEY with per-record salt."""
    key = settings.SECRET_KEY.encode("utf-8")
    message = f"{purpose}:{salt}:{raw_value}".encode()
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def verify_secret(raw_value, salt, expected_hash, *, purpose):
    """Verify a secret value in constant time against its stored HMAC-SHA256 digest."""
    if not raw_value or not salt or not expected_hash:
        return False
    candidate = hash_secret(str(raw_value), salt, purpose=purpose)
    return hmac.compare_digest(candidate, expected_hash)


def _refresh_lifetime_for(remember_me):
    if remember_me:
        return timedelta(days=getattr(settings, "JWT_REFRESH_TOKEN_REMEMBER_DAYS", 30))
    return timedelta(days=getattr(settings, "JWT_REFRESH_TOKEN_DAYS", 1))


def issue_token_pair(user, *, remember_me=False):
    """Mint a SimpleJWT (access, refresh) pair and record the refresh expiry accurately."""
    refresh = RefreshToken.for_user(user)
    remember_flag = bool(remember_me)
    refresh["rem"] = remember_flag

    lifetime = _refresh_lifetime_for(remember_flag)
    refresh.set_exp(lifetime=lifetime)

    jti = refresh.get("jti")
    if jti:
        OutstandingToken.objects.filter(jti=jti).update(
            expires_at=timezone.now() + lifetime,
            token=str(refresh),
        )

    access = str(refresh.access_token)
    return access, str(refresh), remember_flag


def issue_tokens_for_user(user, *, remember_me=False):
    """Mint a SimpleJWT token pair and return a structured dictionary."""
    access_token, refresh_token, remember_flag = issue_token_pair(
        user,
        remember_me=remember_me,
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "remember_me": remember_flag,
    }


def rotate_refresh_token(raw_refresh_token):
    """Validate, blacklist old refresh token, and mint a fresh rotated (access, refresh) pair.

    Raises TokenError if invalid, expired, blacklisted, or user is no longer active/verified.
    """
    if not raw_refresh_token or not isinstance(raw_refresh_token, str):
        raise TokenError("Refresh token missing.")

    token = RefreshToken(raw_refresh_token)
    # Explicitly verify blacklist state (SimpleJWT checks this on blacklist-enabled RefreshToken)
    token.check_blacklist()

    user_id = token.get("user_id")
    if not user_id:
        raise TokenError("Refresh token subject missing.")

    try:
        user = User.objects.get(pk=user_id)
    except (User.DoesNotExist, ValueError) as exc:
        raise TokenError("Account associated with token was not found.") from exc

    if not is_user_account_eligible(user) or user.is_locked:
        token.blacklist()
        raise TokenError("Account is not eligible to refresh sessions.")

    remember_me = bool(token.get("rem", False))

    # Blacklist the consumed refresh token before issuing its successor
    token.blacklist()

    new_access, new_refresh, remember_flag = issue_token_pair(user, remember_me=remember_me)
    return user, new_access, new_refresh, remember_flag


def revoke_refresh_token(raw_refresh_token):
    """Blacklist a refresh token safely; ignores already-expired or already-blacklisted tokens."""
    if not raw_refresh_token or not isinstance(raw_refresh_token, str):
        return False
    try:
        token = RefreshToken(raw_refresh_token)
        token.blacklist()
        return True
    except TokenError:
        return False


def revoke_all_user_refresh_tokens(user):
    """Revoke every outstanding refresh token belonging to the given user."""
    outstanding = OutstandingToken.objects.filter(user=user).exclude(
        id__in=BlacklistedToken.objects.values_list("token_id", flat=True)
    )
    tokens_to_blacklist = [BlacklistedToken(token=item) for item in outstanding]
    if tokens_to_blacklist:
        BlacklistedToken.objects.bulk_create(tokens_to_blacklist, ignore_conflicts=True)
    return len(tokens_to_blacklist)


def _normalize_samesite(raw_value):
    cleaned = str(raw_value or "").strip().lower()
    if cleaned == "none":
        return "None"
    if cleaned == "strict":
        return "Strict"
    return "Lax"


def set_auth_cookies(response, *, access_token, refresh_token, remember_me=False):
    """Attach HttpOnly JWT access and refresh cookies using centralized security settings."""
    samesite = _normalize_samesite(getattr(settings, "AUTH_COOKIE_SAMESITE", "Lax"))
    secure = bool(getattr(settings, "AUTH_COOKIE_SECURE", not settings.DEBUG))
    # Browsers reject SameSite=None cookies unless Secure is also set.
    if samesite == "None":
        secure = True
    domain = getattr(settings, "AUTH_COOKIE_DOMAIN", None)

    access_name = getattr(settings, "AUTH_ACCESS_COOKIE_NAME", "mg_access_token")
    refresh_name = getattr(settings, "AUTH_REFRESH_COOKIE_NAME", "mg_refresh_token")
    access_path = getattr(settings, "AUTH_ACCESS_COOKIE_PATH", "/")
    refresh_path = getattr(settings, "AUTH_REFRESH_COOKIE_PATH", "/api/v1/auth/")

    access_max_age = int(getattr(settings, "JWT_ACCESS_TOKEN_MINUTES", 15)) * 60
    refresh_max_age = (
        int(_refresh_lifetime_for(True).total_seconds()) if remember_me else None
    )

    response.set_cookie(
        key=access_name,
        value=access_token,
        max_age=access_max_age,
        httponly=True,
        secure=secure,
        samesite=samesite,
        domain=domain,
        path=access_path,
    )
    response.set_cookie(
        key=refresh_name,
        value=refresh_token,
        max_age=refresh_max_age,  # None => browser session cookie when remember_me is False
        httponly=True,
        secure=secure,
        samesite=samesite,
        domain=domain,
        path=refresh_path,
    )


def clear_auth_cookies(response):
    """Expire and remove both HttpOnly JWT authentication cookies."""
    domain = getattr(settings, "AUTH_COOKIE_DOMAIN", None)
    samesite = _normalize_samesite(getattr(settings, "AUTH_COOKIE_SAMESITE", "Lax"))
    secure = bool(getattr(settings, "AUTH_COOKIE_SECURE", not settings.DEBUG)) or samesite == "None"
    access_name = getattr(settings, "AUTH_ACCESS_COOKIE_NAME", "mg_access_token")
    refresh_name = getattr(settings, "AUTH_REFRESH_COOKIE_NAME", "mg_refresh_token")
    access_path = getattr(settings, "AUTH_ACCESS_COOKIE_PATH", "/")
    refresh_path = getattr(settings, "AUTH_REFRESH_COOKIE_PATH", "/api/v1/auth/")

    response.delete_cookie(key=access_name, path=access_path, domain=domain, samesite=samesite)
    response.delete_cookie(key=refresh_name, path=refresh_path, domain=domain, samesite=samesite)
    response.cookies[access_name]["httponly"] = True
    response.cookies[refresh_name]["httponly"] = True
    if secure:
        response.cookies[access_name]["secure"] = True
        response.cookies[refresh_name]["secure"] = True

