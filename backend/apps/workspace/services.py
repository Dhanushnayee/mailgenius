"""Service layer for Phase 07 dashboard, navigation, and notification APIs.

Strictly queries persisted PostgreSQL records scoped to the authenticated user.
Never fabricates email counts, AI generations, historical activity, or fake notifications.
"""

from datetime import timedelta

from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.accounts.constants import AuditAction, UserRole
from apps.accounts.models import AccountAuditLog
from apps.accounts.services.profile_service import (
    get_or_create_preferences,
    get_or_create_profile,
)

# Human-readable labels & categories for real AccountAuditLog actions
AUDIT_ACTION_META = {
    AuditAction.PROFILE_UPDATED: {
        "title": "Profile updated",
        "description": "Updated personal or professional profile details.",
        "category": "profile",
    },
    AuditAction.AVATAR_UPLOADED: {
        "title": "Profile photo uploaded",
        "description": "Uploaded a new private profile picture.",
        "category": "profile",
    },
    AuditAction.AVATAR_REMOVED: {
        "title": "Profile photo removed",
        "description": "Removed profile picture from private storage.",
        "category": "profile",
    },
    AuditAction.ONBOARDING_UPDATED: {
        "title": "Onboarding progress saved",
        "description": "Saved workspace onboarding step selections.",
        "category": "account",
    },
    AuditAction.ONBOARDING_COMPLETED: {
        "title": "Onboarding completed",
        "description": "Completed initial MailGenius AI workspace setup.",
        "category": "account",
    },
    AuditAction.ONBOARDING_RESTARTED: {
        "title": "Onboarding restarted",
        "description": "Restarted the workspace onboarding wizard.",
        "category": "account",
    },
    AuditAction.PREFERENCES_UPDATED: {
        "title": "Preferences updated",
        "description": "Updated AI writing, display, or notification preferences.",
        "category": "preferences",
    },
    AuditAction.PASSWORD_CHANGED: {
        "title": "Password changed",
        "description": "Updated account password and refreshed active sessions.",
        "category": "security",
    },
    AuditAction.EMAIL_CHANGE_REQUESTED: {
        "title": "Email change requested",
        "description": "Initiated a verified email address change.",
        "category": "security",
    },
    AuditAction.EMAIL_CHANGE_CONFIRMED: {
        "title": "Email address updated",
        "description": "Confirmed and updated the primary verified email address.",
        "category": "security",
    },
    AuditAction.DATA_EXPORTED: {
        "title": "Personal data exported",
        "description": "Generated a JSON export of stored personal account data.",
        "category": "security",
    },
    AuditAction.ACCOUNT_DELETION_REQUESTED: {
        "title": "Account deletion requested",
        "description": "Initiated a two-step account deletion confirmation.",
        "category": "security",
    },
    AuditAction.ACCOUNT_DELETION_CONFIRMED: {
        "title": "Account deletion confirmed",
        "description": "Confirmed account deactivation and PII scrubbing.",
        "category": "security",
    },
    AuditAction.GOOGLE_ACCOUNT_CONNECTED: {
        "title": "Google account connected",
        "description": "Linked a verified Google account via OAuth 2.0.",
        "category": "security",
    },
    AuditAction.GOOGLE_ACCOUNT_REAUTHORIZED: {
        "title": "Google account reauthorized",
        "description": "Refreshed Google OAuth 2.0 authorization.",
        "category": "security",
    },
    AuditAction.GOOGLE_ACCOUNT_VERIFIED: {
        "title": "Google connection verified",
        "description": "Verified linked Google account credentials.",
        "category": "security",
    },
    AuditAction.GOOGLE_ACCOUNT_DISCONNECTED: {
        "title": "Google account disconnected",
        "description": "Revoked and unlinked the connected Google account.",
        "category": "security",
    },
    AuditAction.GOOGLE_OAUTH_FAILED: {
        "title": "Google OAuth attempt unsuccessful",
        "description": "A Google account authorization attempt did not complete.",
        "category": "security",
    },
    AuditAction.GMAIL_SCOPE_AUTHORIZED: {
        "title": "Gmail read-only access authorized",
        "description": "Granted least-privilege read-only Gmail permission.",
        "category": "security",
    },
    AuditAction.GMAIL_SYNC_STARTED: {
        "title": "Gmail synchronization started",
        "description": "Started read-only Gmail inbox synchronization.",
        "category": "account",
    },
    AuditAction.GMAIL_SYNC_COMPLETED: {
        "title": "Gmail synchronization completed",
        "description": "Synchronized Gmail messages, threads, labels, and drafts.",
        "category": "account",
    },
    AuditAction.GMAIL_SYNC_FAILED: {
        "title": "Gmail synchronization failed",
        "description": "A Gmail synchronization run encountered an error.",
        "category": "account",
    },
    AuditAction.GMAIL_SYNC_PAUSED: {
        "title": "Gmail synchronization paused",
        "description": "Paused automatic Gmail inbox synchronization.",
        "category": "account",
    },
    AuditAction.GMAIL_SYNC_RESUMED: {
        "title": "Gmail synchronization resumed",
        "description": "Resumed automatic Gmail inbox synchronization.",
        "category": "account",
    },
}

ACTIVITY_CATEGORIES = (
    "all",
    "account",
    "profile",
    "preferences",
    "security",
    "email_created",
    "draft_updated",
    "ai_generation",
    "template_created",
    "gmail_connected",
    "email_sent",
)

FUTURE_ACTIVITY_CATEGORIES = frozenset(
    {
        "email_created",
        "draft_updated",
        "ai_generation",
        "template_created",
        "gmail_connected",
        "email_sent",
    }
)

NOTIFICATION_CATEGORIES = (
    "account",
    "security",
    "billing",
    "subscription",
    "payment",
    "email",
    "scheduled_emails",
    "follow_ups",
    "automation",
    "ai_usage",
    "gmail",
    "system",
)

NOTIFICATION_PREF_FIELDS = (
    "email_notifications",
    "product_updates",
    "security_notifications",
    "usage_alerts",
    "scheduled_email_reminders",
    "follow_up_reminders",
)


def _count_enabled_notification_channels(prefs):
    return sum(1 for field in NOTIFICATION_PREF_FIELDS if bool(getattr(prefs, field, False)))


def build_dashboard_overview(user):
    """Aggregate honest workspace metrics strictly for the authenticated user."""
    profile = get_or_create_profile(user)
    prefs = get_or_create_preferences(user)
    completion_pct, missing_fields = profile.compute_completion()
    audit_count = AccountAuditLog.objects.filter(user_id_snapshot=user.id).count()
    enabled_notifications = _count_enabled_notification_channels(prefs)
    use_case_count = len(profile.use_cases) if isinstance(profile.use_cases, list) else 0

    from apps.emails.constants import DraftStatus
    from apps.emails.models import EmailDraft

    total_drafts_created = EmailDraft.objects.filter(user=user).count()
    active_drafts_count = EmailDraft.objects.filter(
        user=user,
        status__in=[DraftStatus.DRAFT, DraftStatus.READY],
    ).count()

    from apps.integrations.constants import ConnectionStatus as GoogleConnectionStatus
    from apps.integrations.models import GoogleAccountConnection

    connected_google_count = GoogleAccountConnection.objects.filter(
        user=user,
        is_active=True,
        connection_status=GoogleConnectionStatus.CONNECTED,
    ).count()

    try:
        from apps.gmail.constants import EmailSendStatus
        from apps.gmail.models import EmailSendAttempt

        sent_emails_count = EmailSendAttempt.objects.filter(
            user=user,
            status=EmailSendStatus.SENT,
        ).count()
    except Exception:
        sent_emails_count = 0

    metrics = [
        {
            "key": "total_emails_created",
            "label": "Total Emails Created",
            "value": total_drafts_created,
            "available": True,
            "status": "active",
            "status_label": "Local workspace drafts",
            "planned_phase": "Phase 08",
            "route": "/app/email/compose",
        },
        {
            "key": "emails_sent",
            "label": "Emails Sent",
            "value": sent_emails_count,
            "available": True,
            "status": "active",
            "status_label": "Accepted by Gmail",
            "planned_phase": "Phase 16",
            "route": "/app/email/sent",
        },
        {
            "key": "draft_emails",
            "label": "Draft Emails",
            "value": active_drafts_count,
            "available": True,
            "status": "active",
            "status_label": "Saved local drafts",
            "planned_phase": "Phase 08",
            "route": "/app/email/drafts",
        },
        {
            "key": "ai_generations",
            "label": "AI Generations",
            "value": None,
            "available": False,
            "status": "not_yet_connected",
            "status_label": "Available in Phase 09",
            "planned_phase": "Phase 09",
            "route": "/app/ai/generate",
        },
        {
            "key": "scheduled_emails",
            "label": "Scheduled Emails",
            "value": None,
            "available": False,
            "status": "not_yet_connected",
            "status_label": "Available in Phase 18",
            "planned_phase": "Phase 18",
            "route": "/app/email/scheduled",
        },
        {
            "key": "connected_gmail_accounts",
            "label": "Connected Gmail Accounts",
            "value": connected_google_count,
            "available": True,
            "status": "active" if connected_google_count > 0 else "not_connected",
            "status_label": (
                "Google account linked"
                if connected_google_count > 0
                else "Not connected yet"
            ),
            "planned_phase": "Phase 14",
            "route": "/app/settings/connected-accounts",
        },
    ]

    return {
        "generated_at": timezone.now().isoformat(),
        "user_summary": {
            "id": str(user.id),
            "full_name": user.get_full_name(),
            "first_name": user.first_name,
            "email": user.email,
            "role": user.role,
            "role_label": user.get_role_display(),
            "is_staff": bool(user.is_staff),
            "onboarding_completed": bool(profile.onboarding_completed),
            "profile_completion_percentage": completion_pct,
            "missing_profile_fields_count": len(missing_fields),
            "timezone": profile.timezone,
            "preferred_language": profile.preferred_language,
            "default_email_tone": prefs.default_email_tone,
            "date_joined": user.date_joined.isoformat() if user.date_joined else None,
            "last_login": user.last_login.isoformat() if user.last_login else None,
        },
        "metrics": metrics,
        "account_metrics": {
            "profile_completion_percentage": completion_pct,
            "account_activity_events": audit_count,
            "enabled_notification_channels": enabled_notifications,
            "total_notification_channels": len(NOTIFICATION_PREF_FIELDS),
            "configured_use_cases": use_case_count,
        },
    }


def build_dashboard_activity(user, *, category="all", limit=10):
    """Return real AccountAuditLog activity strictly scoped to the requesting user."""
    normalized_category = str(category or "all").strip().lower()
    if normalized_category not in ACTIVITY_CATEGORIES:
        normalized_category = "all"

    safe_limit = max(1, min(int(limit), 50))

    if normalized_category in FUTURE_ACTIVITY_CATEGORIES:
        return {
            "category": normalized_category,
            "items": [],
            "total_count": 0,
            "available_categories": list(ACTIVITY_CATEGORIES),
            "source_available": False,
            "notice": (
                "Email, AI generation, template, and Gmail activity streams connect "
                "when those modules launch in Phases 08–16."
            ),
        }

    qs = AccountAuditLog.objects.filter(user_id_snapshot=user.id).order_by("-created_at")

    if normalized_category != "all":
        matching_actions = [
            action
            for action, meta in AUDIT_ACTION_META.items()
            if meta["category"] == normalized_category
        ]
        qs = qs.filter(action__in=matching_actions)

    total_count = qs.count()
    records = list(qs[:safe_limit])

    items = []
    for record in records:
        meta = AUDIT_ACTION_META.get(
            record.action,
            {
                "title": record.get_action_display(),
                "description": "Recorded workspace account event.",
                "category": "account",
            },
        )
        items.append(
            {
                "id": str(record.id),
                "action": record.action,
                "category": meta["category"],
                "title": meta["title"],
                "description": meta["description"],
                "created_at": record.created_at.isoformat(),
            }
        )

    return {
        "category": normalized_category,
        "items": items,
        "total_count": total_count,
        "available_categories": list(ACTIVITY_CATEGORIES),
        "source_available": True,
        "notice": None,
    }


def build_dashboard_productivity(user):
    """Return real account readiness & 7-day audit trend plus honest future chart statuses."""
    profile = get_or_create_profile(user)
    prefs = get_or_create_preferences(user)
    completion_pct, missing_fields = profile.compute_completion()

    now = timezone.now()
    seven_days_ago = now - timedelta(days=6)
    daily_rows = (
        AccountAuditLog.objects.filter(
            user_id_snapshot=user.id,
            created_at__date__gte=seven_days_ago.date(),
        )
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    counts_by_date = {row["day"].isoformat(): row["count"] for row in daily_rows if row["day"]}

    daily_account_activity = []
    for offset in range(6, -1, -1):
        day_str = (now - timedelta(days=offset)).date().isoformat()
        daily_account_activity.append(
            {
                "date": day_str,
                "events": counts_by_date.get(day_str, 0),
            }
        )

    total_7d_events = sum(entry["events"] for entry in daily_account_activity)

    return {
        "generated_at": now.isoformat(),
        "email_creation_trends": {
            "available": False,
            "planned_phase": "Phase 08 & Phase 19",
            "series": [],
            "message": "Email creation trends populate once email drafting is active in Phase 08.",
        },
        "ai_usage_overview": {
            "available": False,
            "planned_phase": "Phase 09 & Phase 19",
            "monthly_used": None,
            "monthly_limit": None,
            "default_tone": prefs.default_email_tone,
            "default_length": prefs.default_email_length,
            "preferred_language": prefs.preferred_writing_language,
            "writing_style": prefs.writing_style,
            "message": "AI generation usage tracking connects with Gemini integration in Phase 09.",
        },
        "workspace_readiness": {
            "profile_completion_percentage": completion_pct,
            "missing_profile_fields": missing_fields,
            "onboarding_completed": bool(profile.onboarding_completed),
            "enabled_notification_channels": _count_enabled_notification_channels(prefs),
            "total_notification_channels": len(NOTIFICATION_PREF_FIELDS),
            "account_events_last_7_days": total_7d_events,
            "daily_account_activity": daily_account_activity,
        },
    }


def build_getting_started(user):
    """Track onboarding & workspace setup progress using real persisted database state."""
    from apps.integrations.constants import ConnectionStatus as GoogleConnectionStatus
    from apps.integrations.models import GoogleAccountConnection

    profile = get_or_create_profile(user)
    prefs = get_or_create_preferences(user)
    completion_pct, _ = profile.compute_completion()
    google_connected = GoogleAccountConnection.objects.filter(
        user=user,
        is_active=True,
        connection_status=GoogleConnectionStatus.CONNECTED,
    ).exists()

    preferences_configured = bool(
        prefs.version > 1
        or (prefs.default_signature_text or "").strip()
        or profile.onboarding_completed
    )
    profile_ready = bool(completion_pct >= 60 or profile.onboarding_completed)

    steps = [
        {
            "id": "configure_preferences",
            "step_number": 1,
            "title": "Configure preferences",
            "description": (
                "Set your default AI tone, email length, signature, theme, and notification rules."
            ),
            "completed": preferences_configured,
            "available": True,
            "status": "completed" if preferences_configured else "ready",
            "planned_phase": "Phase 06",
            "route": "/app/preferences",
            "cta_label": "Review preferences" if preferences_configured else "Configure now",
        },
        {
            "id": "complete_profile",
            "step_number": 2,
            "title": "Complete your profile",
            "description": (
                f"Your profile is currently {completion_pct}% complete. "
                "Add role, company, and timezone details."
            ),
            "completed": profile_ready,
            "available": True,
            "status": "completed" if profile_ready else "ready",
            "planned_phase": "Phase 06",
            "route": "/app/profile",
            "cta_label": "View profile" if profile_ready else "Complete profile",
        },
        {
            "id": "connect_gmail",
            "step_number": 3,
            "title": "Connect Google Account",
            "description": (
                "Link your verified Google identity securely via OAuth 2.0 in Settings."
            ),
            "completed": google_connected,
            "available": True,
            "status": "completed" if google_connected else "ready",
            "planned_phase": "Phase 14",
            "route": "/app/settings/connected-accounts",
            "cta_label": "Manage account",
        },
        {
            "id": "create_first_email",
            "step_number": 4,
            "title": "Create first email",
            "description": (
                "Compose and save your first structured email draft inside the Email Workspace."
            ),
            "completed": False,
            "available": False,
            "status": "planned",
            "planned_phase": "Phase 08",
            "route": "/app/email/compose",
            "cta_label": "Open workspace",
        },
        {
            "id": "explore_ai_tools",
            "step_number": 5,
            "title": "Explore AI tools",
            "description": (
                "Review the AI Email Generator, Rewrite, Grammar, Tone, and Smart Reply studios."
            ),
            "completed": False,
            "available": False,
            "status": "planned",
            "planned_phase": "Phase 09",
            "route": "/app/ai/generate",
            "cta_label": "Explore AI tools",
        },
        {
            "id": "create_template",
            "step_number": 6,
            "title": "Create a template",
            "description": (
                "Build reusable parameterized templates for recurring outreach and replies."
            ),
            "completed": False,
            "available": False,
            "status": "planned",
            "planned_phase": "Phase 13",
            "route": "/app/templates",
            "cta_label": "Open templates",
        },
    ]

    completed_count = sum(1 for item in steps if item["completed"])
    available_count = sum(1 for item in steps if item["available"])

    return {
        "completed_count": completed_count,
        "available_count": available_count,
        "total_count": len(steps),
        "completion_percentage": round((completed_count / len(steps)) * 100),
        "steps": steps,
    }


def build_navigation_tree(user):
    """Return authoritative, role-aware sidebar navigation metadata for the current user."""
    is_admin = bool(user.is_staff or user.role == UserRole.ADMIN)

    groups = [
        {
            "id": "overview",
            "label": "OVERVIEW",
            "items": [
                {
                    "id": "dashboard",
                    "label": "Dashboard",
                    "path": "/app/dashboard",
                    "implemented": True,
                    "planned_phase": "Phase 07",
                    "badge_count": None,
                },
            ],
        },
        {
            "id": "email-workspace",
            "label": "EMAIL WORKSPACE",
            "items": [
                {
                    "id": "compose",
                    "label": "Compose Email",
                    "path": "/app/email/compose",
                    "implemented": False,
                    "planned_phase": "Phase 08",
                    "badge_count": None,
                },
                {
                    "id": "inbox",
                    "label": "Inbox",
                    "path": "/app/email/inbox",
                    "implemented": False,
                    "planned_phase": "Phase 15",
                    "badge_count": None,
                },
                {
                    "id": "sent",
                    "label": "Sent Emails",
                    "path": "/app/email/sent",
                    "implemented": False,
                    "planned_phase": "Phase 16",
                    "badge_count": None,
                },
                {
                    "id": "drafts",
                    "label": "Drafts",
                    "path": "/app/email/drafts",
                    "implemented": False,
                    "planned_phase": "Phase 08",
                    "badge_count": None,
                },
                {
                    "id": "scheduled",
                    "label": "Scheduled Emails",
                    "path": "/app/email/scheduled",
                    "implemented": False,
                    "planned_phase": "Phase 18",
                    "badge_count": None,
                },
                {
                    "id": "history",
                    "label": "Email History",
                    "path": "/app/email/history",
                    "implemented": False,
                    "planned_phase": "Phase 13",
                    "badge_count": None,
                },
            ],
        },
        {
            "id": "ai-tools",
            "label": "AI TOOLS",
            "items": [
                {
                    "id": "ai-generate",
                    "label": "AI Email Generator",
                    "path": "/app/ai/generate",
                    "implemented": False,
                    "planned_phase": "Phase 09",
                    "badge_count": None,
                },
                {
                    "id": "ai-rewrite",
                    "label": "Rewrite Email",
                    "path": "/app/ai/rewrite",
                    "implemented": False,
                    "planned_phase": "Phase 11",
                    "badge_count": None,
                },
                {
                    "id": "ai-grammar",
                    "label": "Grammar Checker",
                    "path": "/app/ai/grammar",
                    "implemented": False,
                    "planned_phase": "Phase 11",
                    "badge_count": None,
                },
                {
                    "id": "ai-tone",
                    "label": "Tone Changer",
                    "path": "/app/ai/tone",
                    "implemented": False,
                    "planned_phase": "Phase 11",
                    "badge_count": None,
                },
                {
                    "id": "ai-smart-reply",
                    "label": "Smart Reply",
                    "path": "/app/ai/smart-reply",
                    "implemented": False,
                    "planned_phase": "Phase 12",
                    "badge_count": None,
                },
                {
                    "id": "ai-summarize",
                    "label": "Email Summarizer",
                    "path": "/app/ai/summarize",
                    "implemented": False,
                    "planned_phase": "Phase 12",
                    "badge_count": None,
                },
                {
                    "id": "ai-translate",
                    "label": "Email Translator",
                    "path": "/app/ai/translate",
                    "implemented": False,
                    "planned_phase": "Phase 12",
                    "badge_count": None,
                },
                {
                    "id": "ai-subject",
                    "label": "Subject Generator",
                    "path": "/app/ai/subject",
                    "implemented": False,
                    "planned_phase": "Phase 10",
                    "badge_count": None,
                },
            ],
        },
        {
            "id": "productivity",
            "label": "PRODUCTIVITY",
            "items": [
                {
                    "id": "templates",
                    "label": "Email Templates",
                    "path": "/app/templates",
                    "implemented": False,
                    "planned_phase": "Phase 13",
                    "badge_count": None,
                },
                {
                    "id": "saved-templates",
                    "label": "Saved Templates",
                    "path": "/app/templates/saved",
                    "implemented": False,
                    "planned_phase": "Phase 13",
                    "badge_count": None,
                },
                {
                    "id": "documents",
                    "label": "Documents & Resume AI",
                    "path": "/app/documents",
                    "implemented": False,
                    "planned_phase": "Phase 17",
                    "badge_count": None,
                },
                {
                    "id": "voice",
                    "label": "Voice-to-Email",
                    "path": "/app/voice",
                    "implemented": False,
                    "planned_phase": "Phase 17",
                    "badge_count": None,
                },
                {
                    "id": "follow-ups",
                    "label": "Follow-ups",
                    "path": "/app/follow-ups",
                    "implemented": False,
                    "planned_phase": "Phase 18",
                    "badge_count": None,
                },
                {
                    "id": "automation",
                    "label": "Automation",
                    "path": "/app/automation",
                    "implemented": False,
                    "planned_phase": "Phase 18",
                    "badge_count": None,
                },
            ],
        },
        {
            "id": "integrations",
            "label": "INTEGRATIONS",
            "items": [
                {
                    "id": "gmail-accounts",
                    "label": "Gmail Accounts",
                    "path": "/app/integrations/gmail",
                    "implemented": False,
                    "planned_phase": "Phase 14",
                    "badge_count": None,
                },
                {
                    "id": "connected-apps",
                    "label": "Connected Applications",
                    "path": "/app/integrations/apps",
                    "implemented": False,
                    "planned_phase": "Phase 14",
                    "badge_count": None,
                },
            ],
        },
        {
            "id": "insights",
            "label": "INSIGHTS",
            "items": [
                {
                    "id": "analytics",
                    "label": "Analytics",
                    "path": "/app/analytics",
                    "implemented": False,
                    "planned_phase": "Phase 19",
                    "badge_count": None,
                },
                {
                    "id": "usage-statistics",
                    "label": "Usage Statistics",
                    "path": "/app/analytics/usage",
                    "implemented": False,
                    "planned_phase": "Phase 19",
                    "badge_count": None,
                },
            ],
        },
        {
            "id": "account",
            "label": "ACCOUNT",
            "items": [
                {
                    "id": "profile",
                    "label": "My Profile",
                    "path": "/app/profile",
                    "implemented": True,
                    "planned_phase": "Phase 06",
                    "badge_count": None,
                },
                {
                    "id": "preferences",
                    "label": "Preferences",
                    "path": "/app/preferences",
                    "implemented": True,
                    "planned_phase": "Phase 06",
                    "badge_count": None,
                },
                {
                    "id": "settings",
                    "label": "Settings",
                    "path": "/app/settings/account",
                    "implemented": True,
                    "planned_phase": "Phase 06",
                    "badge_count": None,
                },
                {
                    "id": "help",
                    "label": "Help & Support",
                    "path": "/app/help",
                    "implemented": True,
                    "planned_phase": "Phase 07",
                    "badge_count": None,
                },
            ],
        },
    ]

    return {
        "role": user.role,
        "role_label": user.get_role_display(),
        "is_admin": is_admin,
        "groups": groups,
    }


def build_notifications_payload(
    user,
    *,
    category=None,
    status_filter=None,
    date_from=None,
    date_to=None,
    page=1,
    limit=50,
):
    """Return real persisted notification inbox payload scoped to the user (zero fake alerts)."""
    prefs = get_or_create_preferences(user)
    normalized_category = str(category or "").strip().lower() or None
    if normalized_category and normalized_category not in NOTIFICATION_CATEGORIES:
        normalized_category = None

    try:
        from apps.automation.services.notification_service import list_user_notifications

        notifications, unread_count, total_count = list_user_notifications(
            user,
            category=normalized_category,
            status_filter=status_filter,
            date_from=date_from,
            date_to=date_to,
            page=page,
            limit=limit,
        )
        mark_supported = True
        delivery_status = "active_phase_19"
    except Exception:
        notifications, unread_count, total_count = [], 0, 0
        mark_supported = False
        delivery_status = "unavailable"

    safe_page = max(1, int(page or 1))
    safe_limit = max(1, min(int(limit or 50), 100))

    return {
        "notifications": notifications,
        "unread_count": unread_count,
        "total_count": total_count,
        "active_category": normalized_category,
        "active_status": (status_filter or "all").strip().lower(),
        "pagination": {
            "page": safe_page,
            "limit": safe_limit,
            "total": total_count,
            "total_pages": max(1, (total_count + safe_limit - 1) // safe_limit),
        },
        "categories": list(NOTIFICATION_CATEGORIES),
        "mark_as_read_supported": mark_supported,
        "delivery_status": delivery_status,
        "preferences_summary": {
            "in_app_notifications": bool(getattr(prefs, "in_app_notifications", True)),
            "email_notifications": bool(prefs.email_notifications),
            "security_notifications": True,
            "billing_notifications": True,
            "usage_alerts": bool(prefs.usage_alerts),
            "scheduled_email_reminders": bool(prefs.scheduled_email_reminders),
            "follow_up_reminders": bool(prefs.follow_up_reminders),
            "automation_notifications": bool(getattr(prefs, "automation_notifications", True)),
            "gmail_notifications": bool(getattr(prefs, "gmail_notifications", True)),
            "product_updates": bool(prefs.product_updates),
        },
    }
