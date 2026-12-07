"""Rate-limit throttles for Phase 19 billing and webhook endpoints."""

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class BillingReadThrottle(UserRateThrottle):
    scope = "billing_read"


class BillingWriteThrottle(UserRateThrottle):
    scope = "billing_write"


class BillingWebhookThrottle(AnonRateThrottle):
    scope = "billing_webhook"
