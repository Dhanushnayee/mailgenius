"""Extended Phase 18–19 unified notification service (reusing WorkspaceNotification & UserPreferences)."""

from __future__ import annotations

import html
import logging
import uuid

from django.conf import settings
from django.db import IntegrityError
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.accounts.services.email_service import (
    EmailDeliveryError,
    EmailProviderNotConfiguredError,
    send_transactional_email,
)
from apps.accounts.services.profile_service import get_or_create_preferences
from apps.automation.exceptions import ResourceNotFoundError
from apps.automation.models import WorkspaceNotification
from apps.automation.services.notification_delivery import (
    CATEGORY_TO_PREFERENCE_FIELD,
    MANDATORY_NOTIFICATION_CATEGORIES,
    NOTIFICATION_CATEGORIES_PHASE19,
    classify_email_delivery_error,
    should_deliver_notification,
)

logger = logging.getLogger("mailgenius.automation.notifications")


def _get_email_delivery_provider_status() -> dict:
    provider = str(getattr(settings, "EMAIL_PROVIDER", "unconfigured") or "unconfigured").strip().lower()
    feature_enabled = bool(getattr(settings, "NOTIFICATION_EMAIL_DELIVERY_ENABLED", False))
    configured = provider in {"smtp", "resend", "django_test"} and feature_enabled
    return {
        "provider": provider,
        "enabled": feature_enabled,
        "configured": configured,
        "status": "configured" if configured else "not_configured",
        "message": (
            f"Email notification delivery is enabled via '{provider}'."
            if configured
            else (
                "Email notification delivery is pending external configuration "
                "(set EMAIL_PROVIDER and NOTIFICATION_EMAIL_DELIVERY_ENABLED=true). "
                "In-app notifications remain fully active."
            )
        ),
    }


def _resolve_category_preference_field(category: str, explicit_field: str | None) -> str | None:
    if explicit_field:
        return explicit_field
    return CATEGORY_TO_PREFERENCE_FIELD.get((category or "").strip().lower())


def dispatch_notification_email(notification: WorkspaceNotification) -> str:
    """Attempt best-effort email notification delivery reusing Phase 5 transactional email."""
    provider_info = _get_email_delivery_provider_status()
    if not provider_info["configured"]:
        notification.email_delivery_status = "pending_config"
        notification.email_last_error_code = "email_provider_not_configured"
        notification.save(update_fields=["email_delivery_status", "email_last_error_code"])
        return "pending_config"

    app_name = str(getattr(settings, "APP_DISPLAY_NAME", "MailGenius AI"))
    frontend_url = str(getattr(settings, "FRONTEND_URL", "http://localhost:3000")).rstrip("/")
    action_link = (
        f"{frontend_url}{notification.action_url}"
        if notification.action_url
        else f"{frontend_url}/app/notifications"
    )

    subject = f"[{app_name}] {notification.title}"
    text_body = (
        f"{notification.title}\n\n"
        f"{notification.message}\n\n"
        f"View in {app_name}: {action_link}\n"
    )
    html_body = (
        "<div style='font-family:system-ui,-apple-system,sans-serif;max-width:520px;margin:0 auto;padding:24px;color:#0f172a;'>"
        f"<h2 style='margin:0 0 12px;font-size:18px;'>{html.escape(notification.title)}</h2>"
        f"<p style='margin:0 0 16px;font-size:14px;line-height:1.6;'>{html.escape(notification.message)}</p>"
        f"<p style='margin:16px 0 0;'><a href='{html.escape(action_link, quote=True)}' "
        "style='display:inline-block;padding:10px 18px;background:#2563eb;color:#ffffff;text-decoration:none;border-radius:6px;font-size:14px;'>"
        "Open in MailGenius AI</a></p></div>"
    )

    notification.email_attempt_count += 1
    try:
        send_transactional_email(
            recipient=notification.user.email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
        notification.email_delivery_status = "sent"
        notification.email_last_error_code = ""
        notification.email_sent_at = timezone.now()
        notification.save(
            update_fields=[
                "email_attempt_count",
                "email_delivery_status",
                "email_last_error_code",
                "email_sent_at",
            ]
        )
        return "sent"
    except EmailProviderNotConfiguredError:
        notification.email_delivery_status = "pending_config"
        notification.email_last_error_code = "email_provider_not_configured"
        notification.save(
            update_fields=["email_attempt_count", "email_delivery_status", "email_last_error_code"]
        )
        return "pending_config"
    except EmailDeliveryError as exc:
        classification = classify_email_delivery_error(type(exc).__name__, str(exc))
        max_retries = int(getattr(settings, "NOTIFICATION_EMAIL_MAX_RETRIES", 3))
        if classification == "retryable" and notification.email_attempt_count < max_retries:
            notification.email_delivery_status = "queued"
        else:
            notification.email_delivery_status = "failed"
        notification.email_last_error_code = type(exc).__name__[:64]
        notification.save(
            update_fields=["email_attempt_count", "email_delivery_status", "email_last_error_code"]
        )
        return notification.email_delivery_status


def retry_pending_notification_emails(batch_size: int = 25) -> dict:
    """Retry queued notification emails up to NOTIFICATION_EMAIL_MAX_RETRIES."""
    provider_info = _get_email_delivery_provider_status()
    if not provider_info["configured"]:
        return {"attempted": 0, "sent": 0, "status": "pending_config"}
    max_retries = int(getattr(settings, "NOTIFICATION_EMAIL_MAX_RETRIES", 3))
    rows = list(
        WorkspaceNotification.objects.select_related("user")
        .filter(
            deleted_at__isnull=True,
            email_delivery_status="queued",
            email_attempt_count__lt=max_retries,
        )
        .order_by("created_at")[:batch_size]
    )
    sent = 0
    for row in rows:
        if dispatch_notification_email(row) == "sent":
            sent += 1
    return {"attempted": len(rows), "sent": sent, "status": "completed"}


def create_deduped_notification(
    *,
    user,
    dedup_key: str,
    title: str,
    message: str,
    category: str = "automation",
    event_type: str = "",
    severity: str = "info",
    action_url: str = "",
    related_object_type: str = "",
    related_object_id: str = "",
    preference_field: str | None = None,
    is_mandatory: bool = False,
) -> WorkspaceNotification | None:
    """Create a user-scoped notification idempotently using `(user, dedup_key)`.

    Respects `UserPreferences` flags unless the notification is a mandatory
    security or billing alert, and tracks optional email delivery honestly.
    """
    normalized_cat = (category or "automation").strip().lower()[:32]
    mandatory = bool(is_mandatory or normalized_cat in MANDATORY_NOTIFICATION_CATEGORIES)
    resolved_pref_field = _resolve_category_preference_field(normalized_cat, preference_field)

    in_app_enabled = True
    email_enabled = False
    category_enabled = True
    try:
        prefs = get_or_create_preferences(user)
        in_app_enabled = bool(getattr(prefs, "in_app_notifications", True))
        email_enabled = bool(getattr(prefs, "email_notifications", True))
        if resolved_pref_field:
            category_enabled = bool(getattr(prefs, resolved_pref_field, True))
    except Exception:
        pass

    deliver_in_app, attempt_email = should_deliver_notification(
        category=normalized_cat,
        is_mandatory=mandatory,
        in_app_enabled=in_app_enabled,
        email_enabled=email_enabled,
        category_enabled=category_enabled,
    )
    if not deliver_in_app:
        return None

    safe_url = (action_url or "").strip()[:200]
    if safe_url and not (safe_url.startswith("/app/") or safe_url.startswith("/admin")):
        safe_url = ""

    clean_key = str(dedup_key).strip()[:160]
    defaults = {
        "category": normalized_cat,
        "event_type": (event_type or "")[:64],
        "severity": severity if severity in ("info", "success", "warning", "error") else "info",
        "title": str(title).strip()[:160],
        "message": str(message).strip()[:400],
        "action_url": safe_url,
        "related_object_type": (related_object_type or "")[:48],
        "related_object_id": str(related_object_id or "")[:64],
        "is_mandatory": mandatory,
        "email_delivery_status": "queued" if attempt_email else "not_requested",
    }
    try:
        obj, created = WorkspaceNotification.objects.get_or_create(
            user=user,
            dedup_key=clean_key,
            defaults=defaults,
        )
    except IntegrityError:
        return WorkspaceNotification.objects.filter(user=user, dedup_key=clean_key).first()

    if created and attempt_email:
        dispatch_notification_email(obj)
    return obj


def create_workspace_notification(
    *,
    user,
    category: str,
    title: str,
    message: str,
    severity: str = "info",
    action_url: str = "",
    metadata: dict | None = None,
    dedupe_key: str = "",
    is_mandatory: bool = False,
) -> WorkspaceNotification | None:
    """Convenience wrapper used by Phase 19 Billing & Admin services."""
    key = (dedupe_key or f"{category}:{uuid.uuid4().hex[:16]}")[:160]
    default_action = action_url
    if not default_action:
        if category in {"billing", "subscription", "payment"}:
            default_action = "/app/billing"
        elif category == "security":
            default_action = "/app/settings/security"
        else:
            default_action = "/app/notifications"
    return create_deduped_notification(
        user=user,
        dedup_key=key,
        title=title,
        message=message,
        category=category,
        event_type=f"phase19.{category}",
        severity=severity,
        action_url=default_action,
        related_object_type=str((metadata or {}).get("target_type", ""))[:48],
        related_object_id=str(
            (metadata or {}).get("subscription_id")
            or (metadata or {}).get("invoice_id")
            or (metadata or {}).get("actor_id")
            or ""
        )[:64],
        is_mandatory=is_mandatory,
    )


def serialize_notification(obj: WorkspaceNotification) -> dict:
    """Serialize a WorkspaceNotification row into the standard /api/v1/notifications/ shape."""
    return {
        "id": str(obj.id),
        "category": obj.category,
        "event_type": obj.event_type,
        "severity": obj.severity,
        "title": obj.title,
        "message": obj.message,
        "action_url": obj.action_url,
        "related_object_type": obj.related_object_type,
        "related_object_id": obj.related_object_id,
        "is_read": bool(obj.is_read),
        "read_at": obj.read_at.isoformat() if obj.read_at else None,
        "is_archived": bool(obj.is_archived),
        "archived_at": obj.archived_at.isoformat() if obj.archived_at else None,
        "is_mandatory": bool(obj.is_mandatory),
        "email_delivery_status": obj.email_delivery_status,
        "email_sent_at": obj.email_sent_at.isoformat() if obj.email_sent_at else None,
        "created_at": obj.created_at.isoformat() if obj.created_at else None,
    }


def list_user_notifications(
    user,
    *,
    category: str | None = None,
    status_filter: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> tuple[list[dict], int, int]:
    """Return `(serialized_notifications, unread_count, total_count)` scoped strictly to `user`."""
    base_qs = WorkspaceNotification.objects.filter(user=user, deleted_at__isnull=True)
    unread_count = base_qs.filter(is_read=False, is_archived=False).count()

    qs = base_qs
    normalized_status = (status_filter or "").strip().lower()
    if normalized_status == "unread":
        qs = qs.filter(is_read=False, is_archived=False)
    elif normalized_status == "read":
        qs = qs.filter(is_read=True, is_archived=False)
    elif normalized_status == "archived":
        qs = qs.filter(is_archived=True)
    else:
        qs = qs.filter(is_archived=False)

    if category and category != "all":
        qs = qs.filter(category=category)
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)

    total_count = qs.count()
    safe_page = max(1, int(page or 1))
    safe_limit = max(1, min(int(limit or 50), 100))
    offset = (safe_page - 1) * safe_limit
    rows = list(qs.order_by("-created_at")[offset : offset + safe_limit])
    return [serialize_notification(row) for row in rows], unread_count, total_count


def count_unread_notifications(user) -> int:
    """Return the persisted unread non-archived notification count for `user`."""
    return WorkspaceNotification.objects.filter(
        user=user, deleted_at__isnull=True, is_archived=False, is_read=False
    ).count()


def mark_notification_read(*, user, notification_id) -> dict:
    """Mark a single owned notification as read (returns 404 if not owned)."""
    obj = WorkspaceNotification.objects.filter(
        id=notification_id, user=user, deleted_at__isnull=True
    ).first()
    if obj is None:
        raise ResourceNotFoundError("Notification was not found.", code="notification_not_found")
    if not obj.is_read:
        obj.is_read = True
        obj.read_at = timezone.now()
        obj.save(update_fields=["is_read", "read_at"])
    return serialize_notification(obj)


def mark_notification_unread(*, user, notification_id) -> dict:
    """Mark a single owned notification as unread."""
    obj = WorkspaceNotification.objects.filter(
        id=notification_id, user=user, deleted_at__isnull=True
    ).first()
    if obj is None:
        raise ResourceNotFoundError("Notification was not found.", code="notification_not_found")
    if obj.is_read:
        obj.is_read = False
        obj.read_at = None
        obj.save(update_fields=["is_read", "read_at"])
    return serialize_notification(obj)


def archive_notification(*, user, notification_id, archived: bool = True) -> dict:
    """Archive or unarchive an owned notification."""
    obj = WorkspaceNotification.objects.filter(
        id=notification_id, user=user, deleted_at__isnull=True
    ).first()
    if obj is None:
        raise ResourceNotFoundError("Notification was not found.", code="notification_not_found")
    obj.is_archived = bool(archived)
    obj.archived_at = timezone.now() if archived else None
    obj.save(update_fields=["is_archived", "archived_at"])
    return serialize_notification(obj)


def delete_notification(*, user, notification_id) -> None:
    """Soft-delete an owned notification without removing deduplication records."""
    obj = WorkspaceNotification.objects.filter(
        id=notification_id, user=user, deleted_at__isnull=True
    ).first()
    if obj is None:
        raise ResourceNotFoundError("Notification was not found.", code="notification_not_found")
    obj.deleted_at = timezone.now()
    obj.save(update_fields=["deleted_at"])


def mark_all_notifications_read(*, user) -> int:
    """Mark all unread non-archived notifications for `user` as read."""
    now = timezone.now()
    return WorkspaceNotification.objects.filter(
        user=user, deleted_at__isnull=True, is_archived=False, is_read=False
    ).update(is_read=True, read_at=now)


def get_notification_preferences_summary(user) -> dict:
    """Return user notification channel & category preferences plus truthful provider status."""
    prefs = get_or_create_preferences(user)
    return {
        "preferences": {
            "in_app_notifications": bool(getattr(prefs, "in_app_notifications", True)),
            "email_notifications": bool(prefs.email_notifications),
            "security_notifications": True,  # Mandatory — cannot be disabled
            "billing_notifications": True,  # Mandatory — cannot be disabled
            "usage_alerts": bool(prefs.usage_alerts),
            "scheduled_email_reminders": bool(prefs.scheduled_email_reminders),
            "follow_up_reminders": bool(prefs.follow_up_reminders),
            "automation_notifications": bool(getattr(prefs, "automation_notifications", True)),
            "gmail_notifications": bool(getattr(prefs, "gmail_notifications", True)),
            "product_updates": bool(prefs.product_updates),
        },
        "mandatory_categories": sorted(MANDATORY_NOTIFICATION_CATEGORIES),
        "mandatory_explanation": (
            "Critical security alerts (password/account/role changes) and billing/payment alerts "
            "remain enabled to protect account access and subscription continuity."
        ),
        "categories": list(NOTIFICATION_CATEGORIES_PHASE19),
        "email_delivery": _get_email_delivery_provider_status(),
    }


def update_notification_preferences(user, data: dict, *, request=None) -> dict:
    """Update optional notification preferences while enforcing mandatory security/billing alerts."""
    prefs = get_or_create_preferences(user)
    optional_fields = (
        "in_app_notifications",
        "email_notifications",
        "usage_alerts",
        "scheduled_email_reminders",
        "follow_up_reminders",
        "automation_notifications",
        "gmail_notifications",
        "product_updates",
    )
    updated_fields = []
    for field in optional_fields:
        if field in data and isinstance(data[field], bool):
            setattr(prefs, field, data[field])
            updated_fields.append(field)

    # Mandatory security & billing alerts stay enabled server-side
    prefs.security_notifications = True
    prefs.billing_notifications = True
    updated_fields.extend(["security_notifications", "billing_notifications"])

    if updated_fields:
        prefs.version += 1
        updated_fields.extend(["version", "updated_at"])
        prefs.save(update_fields=list(dict.fromkeys(updated_fields)))

        ip_address = None
        user_agent = ""
        if request is not None:
            forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
            ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
            user_agent = str(request.META.get("HTTP_USER_AGENT", "") or "")
        record_audit_event(
            user=user,
            action=AuditAction.NOTIFICATION_PREFERENCES_UPDATED.value,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"updated_fields": sorted(set(updated_fields) - {"version", "updated_at"})},
        )

    return get_notification_preferences_summary(user)
