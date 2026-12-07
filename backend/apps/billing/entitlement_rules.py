"""Pure-Python entitlement resolution and subscription lifecycle rules (Phase 19).

Designed with zero Django ORM imports so pure-Python unit tests can exhaustively
verify entitlement checks, grace periods, downgrades, expirations, and state transitions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone as dt_timezone
from typing import Any, Iterable
from urllib.parse import urljoin, urlparse

from apps.billing.constants import (
    ACTIVE_ENTITLEMENT_STATUSES,
    ALLOWED_SUBSCRIPTION_TRANSITIONS,
    FEATURE_ENTITLEMENT_KEYS,
    INITIAL_PLAN_CONFIGS,
    USAGE_LIMIT_KEYS,
    SubscriptionStatus,
)


DEFAULT_FREE_PLAN_SNAPSHOT = next(
    (plan for plan in INITIAL_PLAN_CONFIGS if plan["is_default_free"]),
    INITIAL_PLAN_CONFIGS[0],
)


@dataclass(frozen=True)
class PlanEntitlementSpec:
    code: str
    name: str
    billing_interval: str
    is_default_free: bool
    features: dict[str, bool] = field(default_factory=dict)
    limits: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class EffectiveEntitlementResult:
    effective_plan_code: str
    effective_plan_name: str
    subscription_status: str
    in_grace_period: bool
    account_suspended: bool
    fallback_to_free: bool
    features: dict[str, bool]
    limits: dict[str, int]
    reason: str

    @property
    def entitlement_source(self) -> str:
        """Canonical source label for API serialization and audit visibility."""
        if self.account_suspended:
            return "suspended"
        if self.fallback_to_free:
            return "free_default"
        if self.in_grace_period:
            return "grace_period"
        return "subscription"


def is_valid_subscription_transition(from_status: str, to_status: str) -> bool:
    """Validate whether a subscription lifecycle transition is permitted."""
    if from_status == to_status:
        return True
    allowed = ALLOWED_SUBSCRIPTION_TRANSITIONS.get(from_status, frozenset())
    return to_status in allowed


def normalize_plan_features(raw_features: dict[str, Any] | None) -> dict[str, bool]:
    """Return a clean boolean map for all canonical feature entitlement keys."""
    source = raw_features if isinstance(raw_features, dict) else {}
    defaults = DEFAULT_FREE_PLAN_SNAPSHOT["features"]
    return {
        key: bool(source.get(key, defaults.get(key, False)))
        for key in FEATURE_ENTITLEMENT_KEYS
    }


def normalize_plan_limits(raw_limits: dict[str, Any] | None) -> dict[str, int]:
    """Return a clean non-negative integer map for all canonical usage limit keys."""
    source = raw_limits if isinstance(raw_limits, dict) else {}
    defaults = DEFAULT_FREE_PLAN_SNAPSHOT["limits"]
    result: dict[str, int] = {}
    for key in USAGE_LIMIT_KEYS:
        val = source.get(key, defaults.get(key, 0))
        try:
            int_val = int(val)
        except (TypeError, ValueError):
            int_val = int(defaults.get(key, 0))
        result[key] = max(0, int_val)
    return result


def build_free_plan_spec(free_plan_override: PlanEntitlementSpec | None = None) -> PlanEntitlementSpec:
    """Return the configured Free plan specification or safe initial default."""
    if free_plan_override is not None:
        return PlanEntitlementSpec(
            code=free_plan_override.code,
            name=free_plan_override.name,
            billing_interval=free_plan_override.billing_interval,
            is_default_free=True,
            features=normalize_plan_features(free_plan_override.features),
            limits=normalize_plan_limits(free_plan_override.limits),
        )
    return PlanEntitlementSpec(
        code=DEFAULT_FREE_PLAN_SNAPSHOT["code"],
        name=DEFAULT_FREE_PLAN_SNAPSHOT["name"],
        billing_interval=DEFAULT_FREE_PLAN_SNAPSHOT["billing_interval"],
        is_default_free=True,
        features=normalize_plan_features(DEFAULT_FREE_PLAN_SNAPSHOT["features"]),
        limits=normalize_plan_limits(DEFAULT_FREE_PLAN_SNAPSHOT["limits"]),
    )


def resolve_effective_entitlements(
    *,
    is_user_active: bool,
    is_user_suspended: bool,
    subscription_status: str | None,
    plan_spec: PlanEntitlementSpec | None,
    current_period_end: datetime | None = None,
    trial_end: datetime | None = None,
    grace_period_end: datetime | None = None,
    free_plan_spec: PlanEntitlementSpec | None = None,
    now: datetime | None = None,
) -> EffectiveEntitlementResult:
    """Resolve effective plan entitlements deterministically for a user.

    Rules:
    1. Suspended or inactive accounts receive zero feature access and zero limits.
    2. Active / Trialing subscriptions grant their plan entitlements while within period/trial.
    3. Past-due subscriptions retain plan entitlements strictly while `now <= grace_period_end`,
       then fall back to the Free plan (preserving user data while blocking new over-limit usage).
    4. Cancelled subscriptions retain paid entitlements until `current_period_end` if still in
       future; once past `current_period_end` (or expired/paused/pending_payment), fall back to Free.
    5. Users with no paid subscription receive the default Free plan entitlements.
    """
    current_time = now or datetime.now(dt_timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=dt_timezone.utc)

    free_spec = build_free_plan_spec(free_plan_spec)

    if is_user_suspended or not is_user_active:
        return EffectiveEntitlementResult(
            effective_plan_code="suspended",
            effective_plan_name="Account Suspended",
            subscription_status=subscription_status or SubscriptionStatus.PAUSED.value,
            in_grace_period=False,
            account_suspended=True,
            fallback_to_free=False,
            features={key: False for key in FEATURE_ENTITLEMENT_KEYS},
            limits={key: 0 for key in USAGE_LIMIT_KEYS},
            reason="Account is suspended or inactive.",
        )

    if plan_spec is None or not subscription_status:
        return EffectiveEntitlementResult(
            effective_plan_code=free_spec.code,
            effective_plan_name=free_spec.name,
            subscription_status=SubscriptionStatus.ACTIVE.value,
            in_grace_period=False,
            account_suspended=False,
            fallback_to_free=True,
            features=free_spec.features,
            limits=free_spec.limits,
            reason="No paid subscription found; default Free plan applied.",
        )

    normalized_plan = PlanEntitlementSpec(
        code=plan_spec.code,
        name=plan_spec.name,
        billing_interval=plan_spec.billing_interval,
        is_default_free=plan_spec.is_default_free,
        features=normalize_plan_features(plan_spec.features),
        limits=normalize_plan_limits(plan_spec.limits),
    )

    if subscription_status == SubscriptionStatus.TRIALING.value:
        if trial_end is None or current_time <= trial_end:
            return EffectiveEntitlementResult(
                effective_plan_code=normalized_plan.code,
                effective_plan_name=normalized_plan.name,
                subscription_status=SubscriptionStatus.TRIALING.value,
                in_grace_period=False,
                account_suspended=False,
                fallback_to_free=False,
                features=normalized_plan.features,
                limits=normalized_plan.limits,
                reason="Active trial period.",
            )
        return EffectiveEntitlementResult(
            effective_plan_code=free_spec.code,
            effective_plan_name=free_spec.name,
            subscription_status=SubscriptionStatus.EXPIRED.value,
            in_grace_period=False,
            account_suspended=False,
            fallback_to_free=True,
            features=free_spec.features,
            limits=free_spec.limits,
            reason="Trial period has ended; reverted to Free plan entitlements.",
        )

    if subscription_status == SubscriptionStatus.ACTIVE.value:
        if normalized_plan.is_default_free or current_period_end is None or current_time <= current_period_end:
            return EffectiveEntitlementResult(
                effective_plan_code=normalized_plan.code,
                effective_plan_name=normalized_plan.name,
                subscription_status=SubscriptionStatus.ACTIVE.value,
                in_grace_period=False,
                account_suspended=False,
                fallback_to_free=False,
                features=normalized_plan.features,
                limits=normalized_plan.limits,
                reason="Active subscription.",
            )
        if grace_period_end is not None and current_time <= grace_period_end:
            return EffectiveEntitlementResult(
                effective_plan_code=normalized_plan.code,
                effective_plan_name=normalized_plan.name,
                subscription_status=SubscriptionStatus.PAST_DUE.value,
                in_grace_period=True,
                account_suspended=False,
                fallback_to_free=False,
                features=normalized_plan.features,
                limits=normalized_plan.limits,
                reason="Subscription period ended; currently within configured grace period.",
            )
        return EffectiveEntitlementResult(
            effective_plan_code=free_spec.code,
            effective_plan_name=free_spec.name,
            subscription_status=SubscriptionStatus.EXPIRED.value,
            in_grace_period=False,
            account_suspended=False,
            fallback_to_free=True,
            features=free_spec.features,
            limits=free_spec.limits,
            reason="Subscription period expired; Free plan entitlements apply.",
        )

    if subscription_status == SubscriptionStatus.PAST_DUE.value:
        if grace_period_end is not None and current_time <= grace_period_end:
            return EffectiveEntitlementResult(
                effective_plan_code=normalized_plan.code,
                effective_plan_name=normalized_plan.name,
                subscription_status=SubscriptionStatus.PAST_DUE.value,
                in_grace_period=True,
                account_suspended=False,
                fallback_to_free=False,
                features=normalized_plan.features,
                limits=normalized_plan.limits,
                reason="Payment past due; entitlements temporarily preserved during grace period.",
            )
        return EffectiveEntitlementResult(
            effective_plan_code=free_spec.code,
            effective_plan_name=free_spec.name,
            subscription_status=SubscriptionStatus.EXPIRED.value,
            in_grace_period=False,
            account_suspended=False,
            fallback_to_free=True,
            features=free_spec.features,
            limits=free_spec.limits,
            reason="Grace period ended after payment failure; Free plan entitlements apply.",
        )

    if subscription_status == SubscriptionStatus.CANCELLED.value:
        if current_period_end is not None and current_time <= current_period_end and not normalized_plan.is_default_free:
            return EffectiveEntitlementResult(
                effective_plan_code=normalized_plan.code,
                effective_plan_name=normalized_plan.name,
                subscription_status=SubscriptionStatus.CANCELLED.value,
                in_grace_period=False,
                account_suspended=False,
                fallback_to_free=False,
                features=normalized_plan.features,
                limits=normalized_plan.limits,
                reason="Subscription cancelled; paid entitlements remain active until period end.",
            )
        return EffectiveEntitlementResult(
            effective_plan_code=free_spec.code,
            effective_plan_name=free_spec.name,
            subscription_status=SubscriptionStatus.CANCELLED.value,
            in_grace_period=False,
            account_suspended=False,
            fallback_to_free=True,
            features=free_spec.features,
            limits=free_spec.limits,
            reason="Subscription cancelled; Free plan entitlements apply.",
        )

    # EXPIRED, PAUSED, PENDING_PAYMENT -> Free plan (never grant unpaid pending_payment!)
    return EffectiveEntitlementResult(
        effective_plan_code=free_spec.code,
        effective_plan_name=free_spec.name,
        subscription_status=subscription_status,
        in_grace_period=False,
        account_suspended=False,
        fallback_to_free=True,
        features=free_spec.features,
        limits=free_spec.limits,
        reason=(
            "Payment verification is still pending; Free plan entitlements remain active."
            if subscription_status == SubscriptionStatus.PENDING_PAYMENT.value
            else f"Subscription is {subscription_status}; Free plan entitlements apply."
        ),
    )


def evaluate_limit_check(
    *,
    entitlements: EffectiveEntitlementResult,
    limit_key: str,
    current_usage: int,
    increment: int = 1,
) -> tuple[bool, dict[str, Any]]:
    """Evaluate whether adding `increment` to `current_usage` stays within the plan cap.

    On downgrade where `current_usage >= limit`, existing data is NEVER deleted;
    new creations are blocked with a clear, structured explanation.
    """
    if entitlements.account_suspended:
        return False, {
            "code": "account_suspended",
            "limit_key": limit_key,
            "plan_code": entitlements.effective_plan_code,
            "message": "Your account is currently suspended.",
        }

    limit_value = int(entitlements.limits.get(limit_key, 0))
    projected = int(current_usage) + int(increment)
    if limit_value <= 0 or projected > limit_value:
        over_after_downgrade = int(current_usage) > limit_value
        return False, {
            "code": "plan_limit_exceeded",
            "limit_key": limit_key,
            "limit": limit_value,
            "current_usage": int(current_usage),
            "plan_code": entitlements.effective_plan_code,
            "plan_name": entitlements.effective_plan_name,
            "existing_data_preserved": True,
            "over_limit_after_downgrade": over_after_downgrade,
            "message": (
                f"Your current {entitlements.effective_plan_name} plan allows up to {limit_value} "
                f"for {limit_key.replace('_', ' ')} (currently using {current_usage}). "
                "Existing records are preserved; upgrade your plan or remove existing items to add more."
            ),
        }

    return True, {
        "limit_key": limit_key,
        "limit": limit_value,
        "current_usage": int(current_usage),
        "remaining": max(0, limit_value - int(current_usage)),
        "plan_code": entitlements.effective_plan_code,
    }


def is_stale_webhook_event(
    *,
    incoming_timestamp: datetime | None,
    last_processed_timestamp: datetime | None,
) -> bool:
    """Return True when an incoming webhook event is strictly older than the latest processed event."""
    if incoming_timestamp is None or last_processed_timestamp is None:
        return False
    inc = incoming_timestamp
    prev = last_processed_timestamp
    if inc.tzinfo is None:
        inc = inc.replace(tzinfo=dt_timezone.utc)
    if prev.tzinfo is None:
        prev = prev.replace(tzinfo=dt_timezone.utc)
    return inc < prev


def validate_allowed_redirect_url(
    url: str,
    *,
    field_name: str,
    allowed_origins: Iterable[str],
    default_origin: str = "",
) -> str:
    """Validate checkout redirect URLs strictly against allowlisted frontend origins.

    Prevents open-redirect attacks via arbitrary external URLs, protocol-relative URLs,
    or javascript:/data: schemes.
    """
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required.")
    if any(ch in cleaned for ch in ("\r", "\n", "\x00")):
        raise ValueError(f"{field_name} contains invalid control characters.")

    normalized_origins: set[tuple[str, str]] = set()
    for origin in allowed_origins:
        parsed_origin = urlparse((origin or "").strip())
        if parsed_origin.scheme in {"http", "https"} and parsed_origin.netloc:
            normalized_origins.add((parsed_origin.scheme.lower(), parsed_origin.netloc.lower()))

    base_origin = (default_origin or "").strip().rstrip("/")
    if base_origin:
        parsed_base = urlparse(base_origin)
        if parsed_base.scheme in {"http", "https"} and parsed_base.netloc:
            normalized_origins.add((parsed_base.scheme.lower(), parsed_base.netloc.lower()))

    # Allow safe root-relative paths (e.g. "/app/billing?checkout=success") resolved to default_origin
    if cleaned.startswith("/") and not cleaned.startswith("//"):
        if not base_origin:
            raise ValueError(f"{field_name} must be an absolute http(s) URL.")
        cleaned = urljoin(f"{base_origin}/", cleaned.lstrip("/"))

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"{field_name} must be a valid http(s) URL.")

    if normalized_origins and (parsed.scheme.lower(), parsed.netloc.lower()) not in normalized_origins:
        raise ValueError(
            f"{field_name} origin is not in the configured frontend allowlist."
        )

    return cleaned
