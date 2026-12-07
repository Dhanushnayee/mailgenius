"""Payment provider registry selecting the single configured gateway (Phase 19)."""

from __future__ import annotations

from django.conf import settings

from apps.billing.constants import PaymentProviderName
from apps.billing.providers.stripe_provider import StripePaymentProvider


def get_payment_provider(provider_name: str | None = None) -> StripePaymentProvider | None:
    """Return the configured payment provider instance, or None when unconfigured."""
    selected = (
        provider_name
        if provider_name is not None
        else str(getattr(settings, "PAYMENT_PROVIDER", "unconfigured") or "unconfigured")
    ).strip().lower()

    if selected == PaymentProviderName.STRIPE.value:
        return StripePaymentProvider(
            secret_key=str(getattr(settings, "STRIPE_SECRET_KEY", "") or ""),
            webhook_secret=str(getattr(settings, "STRIPE_WEBHOOK_SECRET", "") or ""),
            timeout_seconds=int(getattr(settings, "PAYMENT_TIMEOUT_SECONDS", 20)),
        )
    return None


def get_payment_provider_status() -> dict:
    """Return safe, secret-free payment provider status metadata for APIs and health checks."""
    selected = str(getattr(settings, "PAYMENT_PROVIDER", "unconfigured") or "unconfigured").strip().lower()
    if selected != PaymentProviderName.STRIPE.value:
        return {
            "provider": "unconfigured",
            "configured": False,
            "webhook_configured": False,
            "mode": "unconfigured",
            "status": "not_configured",
            "message": (
                "Live payment processing is pending external configuration "
                "(set PAYMENT_PROVIDER=stripe, STRIPE_SECRET_KEY, and STRIPE_WEBHOOK_SECRET)."
            ),
        }

    provider = get_payment_provider(selected)
    configured = bool(provider and provider.is_configured())
    webhook_configured = bool(provider and provider.is_webhook_configured())
    mode = provider.get_mode() if provider else "unconfigured"
    return {
        "provider": PaymentProviderName.STRIPE.value,
        "configured": configured,
        "webhook_configured": webhook_configured,
        "mode": mode,
        "status": "configured" if (configured and webhook_configured) else "not_configured",
        "message": (
            f"Stripe ({mode} mode) is configured for server-verified checkout and webhooks."
            if (configured and webhook_configured)
            else "Stripe credentials or webhook secret are incomplete; live paid checkout is disabled."
        ),
    }
