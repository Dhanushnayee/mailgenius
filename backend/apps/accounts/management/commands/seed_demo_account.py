"""Idempotent management command to seed a secure development/demo account.

Reads DEMO_ACCOUNT_EMAIL, DEMO_ACCOUNT_PASSWORD, and DEMO_ACCOUNT_FULL_NAME from
Django settings / environment variables. Stores the password using Django's configured
Argon2id password hasher and refuses to run in production unless explicitly allowed.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.constants import UserRole
from apps.accounts.services.profile_service import get_or_create_profile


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
        from apps.accounts.services.demo_service import DemoAuthError, ensure_demo_account

        try:
            user, created = ensure_demo_account(
                raw_email=raw_email,
                raw_password=raw_password,
                raw_full_name=raw_full_name,
                role=role,
                is_staff=is_staff,
                job_title=job_title,
                bio=bio,
                sync_existing_fields=True,
            )
        except (ValueError, DemoAuthError) as exc:
            raise CommandError(f"Failed to seed {label}: {exc}") from exc

        profile = get_or_create_profile(user)
        verb = "Created" if created else "Updated"
        self.stdout.write(
            self.style.SUCCESS(
                f"{verb} {label} '{user.email}' (role={user.role}, "
                f"is_staff={user.is_staff}, onboarding_completed={profile.onboarding_completed})."
            )
        )

    def handle(self, *args, **options):
        from apps.accounts.services.demo_service import (
            resolve_demo_admin_config,
            resolve_demo_user_config,
        )

        user_cfg = resolve_demo_user_config(settings)
        admin_cfg = resolve_demo_admin_config(settings)

        if not user_cfg["enabled"] and not options["force"]:
            raise CommandError(
                "Demo account seeding is disabled in this environment. "
                "Set DEMO_ACCOUNT_ENABLED=true or pass --force explicitly."
            )

        raw_email = (options["email"] or user_cfg["email"]).strip()
        raw_password = options["password"] or user_cfg["password"]
        raw_full_name = (options["full_name"] or user_cfg["full_name"]).strip()

        admin_email = (options["admin_email"] or admin_cfg["email"]).strip()
        admin_password = options["admin_password"] or admin_cfg["password"]
        admin_full_name = (options["admin_full_name"] or admin_cfg["full_name"]).strip()
        seed_admin_explicit = bool(
            options["admin"] or options["admin_email"] or options["admin_password"]
        )

        if not seed_admin_explicit or raw_email:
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

