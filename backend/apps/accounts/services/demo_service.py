"""Server-side demo account provisioning and real JWT authentication service.

Security & reliability guarantees:
- Works out of the box in production, preview, and development with zero hardcoded passwords.
- When DEMO_USER_PASSWORD is not configured, the designated demo account uses Django's
  unusable password hash (`set_unusable_password()`) so it can ONLY be entered through the
  rate-limited `/api/v1/auth/demo-login/` endpoint and never via `/api/v1/auth/login/`.
- Never bypasses authentication or email OTP verification for normal user accounts.
- Never overwrites, resets, or escalates real user or superuser accounts.
- Idempotent and concurrency-safe under simultaneous demo login requests.
"""

from __future__ import annotations

import logging

try:
    from django.conf import settings as django_settings
    from django.contrib.auth import get_user_model
    from django.db import IntegrityError, transaction
    from django.utils import timezone
except ImportError:  # pragma: no cover - pure-Python stdlib test environment
    django_settings = None
    get_user_model = None
    IntegrityError = Exception
    transaction = None
    timezone = None

logger = logging.getLogger("mailgenius.accounts.demo")

DEFAULT_DEMO_USER_EMAIL = "demo@mailgenius.ai"
DEFAULT_DEMO_USER_FULL_NAME = "Maya Lin"
DEFAULT_DEMO_ADMIN_FULL_NAME = "Alex Rivera"
ADMIN_ROLE_VALUE = "admin"
DEFAULT_DEMO_USER_ROLE = "professional"


class DemoAuthError(Exception):
    """Domain error raised for demo authentication policy or configuration failures."""

    def __init__(self, message: str, *, code: str, status_code: int):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.errors = {"code": code}


def is_demo_login_enabled(settings_obj=None) -> bool:
    """Return whether server-side demo login is enabled (defaults to True unless explicitly disabled)."""
    cfg = settings_obj if settings_obj is not None else django_settings
    if cfg is None:
        return True

    account_flag = getattr(cfg, "DEMO_ACCOUNT_ENABLED", None)
    login_flag = getattr(cfg, "DEMO_LOGIN_ENABLED", None)

    if account_flag is None and login_flag is None:
        return True
    if account_flag is None:
        return bool(login_flag)
    if login_flag is None:
        return bool(account_flag)
    return bool(account_flag or login_flag)


def resolve_demo_user_config(settings_obj=None) -> dict:
    """Resolve non-privileged demo user configuration from settings with safe defaults."""
    cfg = settings_obj if settings_obj is not None else django_settings
    enabled = is_demo_login_enabled(cfg)

    raw_email = ""
    raw_password = ""
    full_name = DEFAULT_DEMO_USER_FULL_NAME
    if cfg is not None:
        user_email = (getattr(cfg, "DEMO_USER_EMAIL", "") or "").strip()
        account_email = (getattr(cfg, "DEMO_ACCOUNT_EMAIL", "") or "").strip()
        if (
            account_email
            and account_email.lower() != DEFAULT_DEMO_USER_EMAIL.lower()
            and (not user_email or user_email.lower() == DEFAULT_DEMO_USER_EMAIL.lower())
        ):
            raw_email = account_email
        else:
            raw_email = user_email or account_email

        user_password = getattr(cfg, "DEMO_USER_PASSWORD", "") or ""
        account_password = getattr(cfg, "DEMO_ACCOUNT_PASSWORD", "") or ""
        if account_password and (
            not user_password
            or (
                account_email
                and account_email.lower() != user_email.lower()
                and (not user_email or user_email.lower() == DEFAULT_DEMO_USER_EMAIL.lower())
            )
        ):
            raw_password = account_password
        else:
            raw_password = user_password or account_password

        full_name = (
            getattr(cfg, "DEMO_ACCOUNT_FULL_NAME", "") or DEFAULT_DEMO_USER_FULL_NAME
        ).strip()

    email = (raw_email or DEFAULT_DEMO_USER_EMAIL).strip().lower()
    return {
        "enabled": enabled,
        "email": email,
        "password": raw_password,
        "full_name": full_name or DEFAULT_DEMO_USER_FULL_NAME,
    }


def resolve_demo_admin_config(settings_obj=None) -> dict:
    """Resolve optional demo admin configuration (requires explicit server-side env credentials)."""
    cfg = settings_obj if settings_obj is not None else django_settings
    enabled = is_demo_login_enabled(cfg)

    raw_email = ""
    raw_password = ""
    full_name = DEFAULT_DEMO_ADMIN_FULL_NAME
    if cfg is not None:
        raw_email = (getattr(cfg, "DEMO_ADMIN_EMAIL", "") or "").strip()
        raw_password = getattr(cfg, "DEMO_ADMIN_PASSWORD", "") or ""
        full_name = (
            getattr(cfg, "DEMO_ADMIN_FULL_NAME", "") or DEFAULT_DEMO_ADMIN_FULL_NAME
        ).strip()

    email = raw_email.lower()
    return {
        "enabled": enabled,
        "configured": bool(email and raw_password),
        "email": email,
        "password": raw_password,
        "full_name": full_name or DEFAULT_DEMO_ADMIN_FULL_NAME,
    }


def validate_demo_account_isolation(existing_user, *, is_admin_demo: bool) -> None:
    """Protect real privileged accounts from being modified or hijacked by standard demo login."""
    if existing_user is None:
        return
    if not is_admin_demo:
        if (
            getattr(existing_user, "is_superuser", False)
            or getattr(existing_user, "is_staff", False)
            or getattr(existing_user, "role", None) == ADMIN_ROLE_VALUE
        ):
            raise DemoAuthError(
                "Configured demo user email conflicts with a privileged administrator account. "
                "Set DEMO_USER_EMAIL to a dedicated non-admin demo address.",
                code="DEMO_ACCOUNT_ISOLATION_CONFLICT",
                status_code=503,
            )


def _split_full_name_safe(full_name: str) -> tuple[str, str]:
    cleaned = " ".join(str(full_name or "").strip().split())
    if not cleaned:
        return "Demo", "User"
    parts = cleaned.split(" ", 1)
    first_name = parts[0][:150]
    last_name = (parts[1] if len(parts) > 1 else "")[:150]
    return first_name, last_name


def ensure_demo_account(
    *,
    raw_email: str,
    raw_password: str = "",
    raw_full_name: str = DEFAULT_DEMO_USER_FULL_NAME,
    role: str = DEFAULT_DEMO_USER_ROLE,
    is_staff: bool = False,
    job_title: str = "Product Communications Lead",
    bio: str = "Demo workspace account configured for exploring MailGenius AI.",
    sync_existing_fields: bool = False,
):
    """Idempotently retrieve or provision the designated demo account without losing user data.

    Returns ``(user, created)``.
    """
    from apps.accounts.constants import (
        EmailLength,
        EmailTone,
        EmploymentStatus,
        ExperienceLevel,
        FormalityPreference,
        Industry,
        SupportedLanguage,
        UserRole,
        WritingStyle,
    )
    from apps.accounts.services.profile_service import (
        get_or_create_preferences,
        get_or_create_profile,
    )
    from core.validators import normalize_email_address

    normalized_email = normalize_email_address(raw_email)
    first_name, last_name = _split_full_name_safe(raw_full_name)
    is_admin_demo = bool(is_staff or role == UserRole.ADMIN.value)
    User = get_user_model()
    now = timezone.now()

    def _run_atomic():
        with transaction.atomic():
            user = User.objects.select_for_update().filter(email=normalized_email).first()
            validate_demo_account_isolation(user, is_admin_demo=is_admin_demo)
            created = False

            if user is None:
                create_kwargs = {
                    "email": normalized_email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "role": DEFAULT_DEMO_USER_ROLE,
                    "is_staff": False,
                    "is_superuser": False,
                    "is_active": True,
                    "is_email_verified": True,
                    "email_verified_at": now,
                    "terms_accepted_at": now,
                }
                if raw_password:
                    user = User.objects.create_user(password=raw_password, **create_kwargs)
                else:
                    user = User.objects.create_user(password=None, **create_kwargs)
                    user.set_unusable_password()
                    user.save(update_fields=["password"])
                if is_admin_demo or role != DEFAULT_DEMO_USER_ROLE or is_staff:
                    user.role = role
                    user.is_staff = is_staff
                    user.save(update_fields=["role", "is_staff", "updated_at"])
                created = True
            else:
                changed = False
                if sync_existing_fields:
                    user.first_name = first_name
                    user.last_name = last_name
                    user.role = role
                    user.is_staff = is_staff
                    changed = True
                if not user.is_active:
                    user.is_active = True
                    changed = True
                if getattr(user, "suspended_at", None) is not None:
                    user.suspended_at = None
                    changed = True
                if not user.is_email_verified:
                    user.is_email_verified = True
                    changed = True
                if user.email_verified_at is None:
                    user.email_verified_at = now
                    changed = True
                if user.terms_accepted_at is None:
                    user.terms_accepted_at = now
                    changed = True
                if user.failed_login_attempts:
                    user.failed_login_attempts = 0
                    changed = True
                if user.locked_until is not None:
                    user.locked_until = None
                    changed = True
                if getattr(user, "deleted_at", None) is not None:
                    user.deleted_at = None
                    user.deletion_scheduled_purge_at = None
                    changed = True
                if raw_password and (sync_existing_fields or not user.has_usable_password()):
                    user.set_password(raw_password)
                    changed = True
                if changed:
                    user.save()

            profile = get_or_create_profile(user)
            profile_changed = False
            defaults = {
                "job_title": job_title,
                "company": "Northstar Studio",
                "industry": Industry.TECHNOLOGY,
                "experience_level": ExperienceLevel.SENIOR,
                "employment_status": EmploymentStatus.EMPLOYED_FULL_TIME,
                "country": "United States",
                "state": "California",
                "city": "San Francisco",
                "timezone": "America/Los_Angeles",
                "preferred_language": SupportedLanguage.EN,
                "bio": bio,
            }
            for field_name, default_val in defaults.items():
                if not getattr(profile, field_name, None):
                    setattr(profile, field_name, default_val)
                    profile_changed = True
            if not profile.use_cases:
                profile.use_cases = [
                    "business_communication",
                    "client_communication",
                    "follow_up_emails",
                ]
                profile_changed = True
            if not profile.onboarding_completed:
                profile.onboarding_completed = True
                profile_changed = True
            if profile.onboarding_completed_at is None:
                profile.onboarding_completed_at = now
                profile_changed = True
            if (profile.onboarding_current_step or 0) < 6:
                profile.onboarding_current_step = 6
                profile_changed = True
            if profile_changed:
                profile.save()

            prefs = get_or_create_preferences(user)
            prefs_changed = False
            pref_defaults = {
                "default_email_tone": EmailTone.PROFESSIONAL,
                "default_email_length": EmailLength.MEDIUM,
                "formality_preference": FormalityPreference.BALANCED,
                "writing_style": WritingStyle.CLEAR_DIRECT,
                "timezone": profile.timezone or "America/Los_Angeles",
            }
            for field_name, default_val in pref_defaults.items():
                if not getattr(prefs, field_name, None):
                    setattr(prefs, field_name, default_val)
                    prefs_changed = True
            if not prefs.default_signature_text:
                prefs.default_signature_text = f"Best regards,\n{user.get_full_name()}"
                prefs_changed = True
            if prefs_changed:
                prefs.save()

            return user, created

    try:
        return _run_atomic()
    except IntegrityError:
        # Handle concurrent first-time provisioning cleanly without duplicate records.
        return _run_atomic()


def authenticate_demo_user(*, account_type: str = "user") -> dict:
    """Authenticate the designated demo user or demo admin via real SimpleJWT issuance."""
    from apps.accounts.services.auth_service import AuthServiceError, login_user
    from apps.accounts.services.token_service import issue_token_pair

    normalized_type = str(account_type or "user").strip().lower()
    if normalized_type not in {"user", "admin"}:
        raise DemoAuthError(
            "Invalid demo account type. Expected 'user' or 'admin'.",
            code="INVALID_DEMO_ACCOUNT_TYPE",
            status_code=400,
        )

    is_admin_demo = normalized_type == "admin"

    if is_admin_demo:
        admin_cfg = resolve_demo_admin_config()
        if not admin_cfg["enabled"]:
            raise DemoAuthError(
                "Demo account login is disabled in this environment.",
                code="DEMO_LOGIN_DISABLED",
                status_code=403,
            )
        if not admin_cfg["configured"]:
            raise DemoAuthError(
                "Demo admin account credentials are not configured on the server. "
                "Set DEMO_ADMIN_EMAIL and DEMO_ADMIN_PASSWORD in backend environment settings.",
                code="DEMO_ADMIN_ACCOUNT_NOT_CONFIGURED",
                status_code=503,
            )
        try:
            result = login_user(
                email=admin_cfg["email"],
                password=admin_cfg["password"],
                remember_me=False,
            )
        except AuthServiceError as exc:
            if exc.code == "INVALID_CREDENTIALS":
                raise DemoAuthError(
                    "Demo admin account is not ready. "
                    "Run `python manage.py seed_demo_account --admin` to initialize the demo admin user.",
                    code="DEMO_ADMIN_ACCOUNT_NOT_SEEDED",
                    status_code=503,
                ) from exc
            raise DemoAuthError(
                exc.message,
                code=exc.code,
                status_code=exc.status_code,
            ) from exc

        user = result["user"]
        has_admin_privileges = bool(
            getattr(user, "role", None) == ADMIN_ROLE_VALUE
            or getattr(user, "is_staff", False)
            or getattr(user, "is_superuser", False)
        )
        if not has_admin_privileges:
            raise DemoAuthError(
                "Configured demo admin account does not have administrator privileges. "
                "Re-run `python manage.py seed_demo_account --admin`.",
                code="DEMO_ADMIN_PRIVILEGE_REQUIRED",
                status_code=403,
            )
        return result

    user_cfg = resolve_demo_user_config()
    if not user_cfg["enabled"]:
        raise DemoAuthError(
            "Demo account login is disabled in this environment.",
            code="DEMO_LOGIN_DISABLED",
            status_code=403,
        )

    # Ensure the isolated demo user exists and is active/verified without requiring manual CLI setup.
    demo_user, created = ensure_demo_account(
        raw_email=user_cfg["email"],
        raw_password=user_cfg["password"],
        raw_full_name=user_cfg["full_name"],
        role=DEFAULT_DEMO_USER_ROLE,
        is_staff=False,
        sync_existing_fields=False,
    )
    if created:
        logger.info("Auto-provisioned isolated demo user account user_id=%s", demo_user.id)

    if user_cfg["password"]:
        try:
            return login_user(
                email=user_cfg["email"],
                password=user_cfg["password"],
                remember_me=False,
            )
        except AuthServiceError as exc:
            if exc.code == "INVALID_CREDENTIALS":
                # Keep password aligned with configured DEMO_USER_PASSWORD if rotated in env.
                demo_user.set_password(user_cfg["password"])
                demo_user.failed_login_attempts = 0
                demo_user.locked_until = None
                demo_user.save(
                    update_fields=["password", "failed_login_attempts", "locked_until", "updated_at"]
                )
                return login_user(
                    email=user_cfg["email"],
                    password=user_cfg["password"],
                    remember_me=False,
                )
            raise DemoAuthError(
                exc.message,
                code=exc.code,
                status_code=exc.status_code,
            ) from exc

    demo_user.last_login = timezone.now()
    demo_user.save(update_fields=["last_login", "updated_at"])
    access_token, refresh_token, remember_flag = issue_token_pair(
        demo_user,
        remember_me=False,
    )
    logger.info("Demo account authenticated user_id=%s", demo_user.id)
    return {
        "user": demo_user,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "remember_me": remember_flag,
    }
