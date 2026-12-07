"""Idempotent management command to seed a secure development/demo account.

Reads DEMO_ACCOUNT_EMAIL, DEMO_ACCOUNT_PASSWORD, and DEMO_ACCOUNT_FULL_NAME from
Django settings / environment variables. Stores the password using Django's configured
Argon2id password hasher and refuses to run in production unless explicitly allowed.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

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
from apps.accounts.services.auth_service import split_full_name
from apps.accounts.services.profile_service import (
    get_or_create_preferences,
    get_or_create_profile,
)
from core.validators import normalize_email_address

User = get_user_model()


class Command(BaseCommand):
    help = (
        "Create or update the MailGenius AI demo user and optional demo admin accounts "
        "idempotently (development/demo environments only)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--email",
            type=str,
            default="",
            help="Override demo email (defaults to DEMO_ACCOUNT_EMAIL setting).",
        )
        parser.add_argument(
            "--password",
            type=str,
            default="",
            help="Override demo password (defaults to DEMO_ACCOUNT_PASSWORD setting).",
        )
        parser.add_argument(
            "--full-name",
            type=str,
            default="",
            help="Override demo full name (defaults to DEMO_ACCOUNT_FULL_NAME setting).",
        )
        parser.add_argument(
            "--admin",
            action="store_true",
            help="Seed the demo admin account (uses DEMO_ADMIN_EMAIL/DEMO_ADMIN_PASSWORD or --admin-* flags).",
        )
        parser.add_argument(
            "--admin-email",
            type=str,
            default="",
            help="Override demo admin email (defaults to DEMO_ADMIN_EMAIL setting).",
        )
        parser.add_argument(
            "--admin-password",
            type=str,
            default="",
            help="Override demo admin password (defaults to DEMO_ADMIN_PASSWORD setting).",
        )
        parser.add_argument(
            "--admin-full-name",
            type=str,
            default="",
            help="Override demo admin full name (defaults to DEMO_ADMIN_FULL_NAME setting).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Allow seeding even when DEMO_LOGIN_ENABLED is False.",
        )

    def _seed_account(
        self,
        *,
        raw_email: str,
        raw_password: str,
        raw_full_name: str,
        role: str,
        is_staff: bool,
        job_title: str,
        bio: str,
        label: str,
    ):
        try:
            normalized_email = normalize_email_address(raw_email)
        except ValueError as exc:
            raise CommandError(f"Invalid {label} email address: {exc}") from exc

        first_name, last_name = split_full_name(raw_full_name)
        now = timezone.now()

        with transaction.atomic():
            user = User.objects.filter(email=normalized_email).first()
            created = False

            if user is None:
                user = User.objects.create_user(
                    email=normalized_email,
                    password=raw_password,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    is_staff=is_staff,
                    is_active=True,
                    is_email_verified=True,
                    email_verified_at=now,
                    terms_accepted_at=now,
                )
                created = True
            else:
                user.first_name = first_name
                user.last_name = last_name
                user.role = role
                user.is_staff = is_staff
                user.is_active = True
                user.is_email_verified = True
                if user.email_verified_at is None:
                    user.email_verified_at = now
                if user.terms_accepted_at is None:
                    user.terms_accepted_at = now
                user.failed_login_attempts = 0
                user.locked_until = None
                user.deleted_at = None
                user.deletion_scheduled_purge_at = None
                user.set_password(raw_password)
                user.save()

            profile = get_or_create_profile(user)
            profile.job_title = profile.job_title or job_title
            profile.company = profile.company or "Northstar Studio"
            profile.industry = profile.industry or Industry.TECHNOLOGY
            profile.experience_level = profile.experience_level or ExperienceLevel.SENIOR
            profile.employment_status = (
                profile.employment_status or EmploymentStatus.EMPLOYED_FULL_TIME
            )
            profile.country = profile.country or "United States"
            profile.state = profile.state or "California"
            profile.city = profile.city or "San Francisco"
            profile.timezone = profile.timezone or "America/Los_Angeles"
            profile.preferred_language = profile.preferred_language or SupportedLanguage.EN
            profile.bio = profile.bio or bio
            if not profile.use_cases:
                profile.use_cases = [
                    "business_communication",
                    "client_communication",
                    "follow_up_emails",
                ]
            profile.onboarding_completed = True
            if profile.onboarding_completed_at is None:
                profile.onboarding_completed_at = now
            profile.onboarding_current_step = 6
            profile.save()

            prefs = get_or_create_preferences(user)
            prefs.default_email_tone = prefs.default_email_tone or EmailTone.PROFESSIONAL
            prefs.default_email_length = prefs.default_email_length or EmailLength.MEDIUM
            prefs.formality_preference = (
                prefs.formality_preference or FormalityPreference.BALANCED
            )
            prefs.writing_style = prefs.writing_style or WritingStyle.CLEAR_DIRECT
            prefs.timezone = profile.timezone
            if not prefs.default_signature_text:
                prefs.default_signature_text = f"Best regards,\n{user.get_full_name()}"
            prefs.save()

        verb = "Created" if created else "Updated"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} {label} '{user.email}' (role={user.role}, "
                f"is_staff={user.is_staff}, onboarding_completed={profile.onboarding_completed})."
            )
        )

    def handle(self, *args, **options):
        demo_enabled = bool(
            getattr(settings, "DEMO_ACCOUNT_ENABLED", False)
            or getattr(settings, "DEMO_LOGIN_ENABLED", False)
        )
        if not demo_enabled and not options["force"]:
            raise CommandError(
                "Demo account seeding is disabled in this environment. "
                "Set DEMO_ACCOUNT_ENABLED=true or pass --force explicitly."
            )

        raw_email = (
            options["email"]
            or getattr(settings, "DEMO_USER_EMAIL", "")
            or getattr(settings, "DEMO_ACCOUNT_EMAIL", "")
        )
        raw_password = (
            options["password"]
            or getattr(settings, "DEMO_USER_PASSWORD", "")
            or getattr(settings, "DEMO_ACCOUNT_PASSWORD", "")
        )
        raw_full_name = options["full_name"] or getattr(
            settings, "DEMO_ACCOUNT_FULL_NAME", "Maya Lin"
        )

        admin_email = options["admin_email"] or getattr(settings, "DEMO_ADMIN_EMAIL", "")
        admin_password = options["admin_password"] or getattr(settings, "DEMO_ADMIN_PASSWORD", "")
        admin_full_name = options["admin_full_name"] or getattr(
            settings, "DEMO_ADMIN_FULL_NAME", "Alex Rivera"
        )
        seed_admin_explicit = bool(
            options["admin"] or options["admin_email"] or options["admin_password"]
        )

        if not seed_admin_explicit or (raw_email and raw_password):
            if not raw_email or not raw_password:
                raise CommandError(
                    "DEMO_USER_EMAIL and DEMO_USER_PASSWORD must be configured "
                    "via environment variables or command flags."
                )
            self._seed_account(
                raw_email=raw_email,
                raw_password=raw_password,
                raw_full_name=raw_full_name,
                role=UserRole.PROFESSIONAL,
                is_staff=False,
                job_title="Product Communications Lead",
                bio="Demo workspace account configured for exploring MailGenius AI.",
                label="demo account",
            )

        if seed_admin_explicit or (admin_email and admin_password):
            if not admin_email or not admin_password:
                raise CommandError(
                    "DEMO_ADMIN_EMAIL and DEMO_ADMIN_PASSWORD must be configured "
                    "via environment variables or --admin-email/--admin-password flags."
                )
            self._seed_account(
                raw_email=admin_email,
                raw_password=admin_password,
                raw_full_name=admin_full_name,
                role=UserRole.ADMIN,
                is_staff=True,
                job_title="Platform Administrator",
                bio="Demo administrator account configured for exploring the MailGenius AI Admin Console.",
                label="demo admin account",
            )

