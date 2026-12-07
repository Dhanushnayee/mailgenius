"""Idempotent management command to seed initial configurable Phase 19 subscription plans."""

from django.core.management.base import BaseCommand

from apps.billing.services.entitlement_service import ensure_default_plans_seeded


class Command(BaseCommand):
    help = "Idempotently seed the initial configurable MailGenius AI subscription plans."

    def handle(self, *args, **options):
        plans = ensure_default_plans_seeded()
        self.stdout.write(
            self.style.SUCCESS(
                f"Verified {len(plans)} configurable subscription plans: "
                + ", ".join(plan.code for plan in plans)
            )
        )
