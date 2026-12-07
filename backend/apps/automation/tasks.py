"""Background worker tasks for Phase 18 with optional Celery integration.

Uses PostgreSQL as the durable source of truth so scheduled emails, follow-up due scans,
and scheduled automations survive server restarts.
- Runs directly via `python manage.py run_automation_worker` with ZERO extra dependencies.
- Automatically exposes Celery `@shared_task` adapters when `celery` is installed.
"""

from __future__ import annotations

import logging
import socket

logger = logging.getLogger("mailgenius.automation.tasks")

try:
    from celery import shared_task as _celery_shared_task

    CELERY_AVAILABLE = True
except ImportError:  # pragma: no cover — optional dependency
    CELERY_AVAILABLE = False

    def _celery_shared_task(*_args, **_kwargs):
        def _decorator(fn):
            return fn

        return _decorator


def _default_worker_id(prefix: str) -> str:
    host = socket.gethostname()[:32]
    return f"{prefix}:{host}"


@_celery_shared_task(name="automation.process_due_scheduled_emails", ignore_result=False)
def process_due_scheduled_emails_task(batch_size: int | None = None, worker_id: str | None = None) -> dict:
    """Recover stale claims and send due scheduled emails via Phase 16 GmailSendService."""
    from apps.automation.services.scheduling_service import ScheduledEmailService

    return ScheduledEmailService().run_due_batch(
        worker_id=worker_id or _default_worker_id("sched"),
        batch_size=batch_size,
    )


@_celery_shared_task(name="automation.scan_due_followups", ignore_result=False)
def scan_due_followups_task(batch_size: int = 50) -> dict:
    """Transition due follow-ups, emit deduped notifications, and trigger `followup_due` rules."""
    from apps.automation.services.followup_service import FollowUpService

    return FollowUpService().scan_due_followups(batch_size=batch_size)


@_celery_shared_task(name="automation.process_due_automations", ignore_result=False)
def process_due_automations_task(batch_size: int = 25, worker_id: str | None = None) -> dict:
    """Claim and run due one-shot `scheduled_datetime` automation rules."""
    from apps.automation.services.automation_service import EmailAutomationService

    return EmailAutomationService().process_due_scheduled_automations(
        worker_id=worker_id or _default_worker_id("auto"),
        batch_size=batch_size,
    )


@_celery_shared_task(name="automation.recover_stale_claims", ignore_result=False)
def recover_stale_automation_claims_task() -> dict:
    """Recover expired worker leases on scheduled emails."""
    from apps.automation.services.scheduling_service import ScheduledEmailService

    recovered = ScheduledEmailService().recover_stale_claims()
    return {"recovered_stale_scheduled": recovered}


@_celery_shared_task(name="automation.retry_notification_emails", ignore_result=False)
def retry_notification_emails_task(batch_size: int = 25) -> dict:
    """Retry queued optional notification emails when an email provider is configured."""
    from apps.automation.services.notification_service import retry_pending_notification_emails

    return retry_pending_notification_emails(batch_size=batch_size)


def run_automation_tick(*, batch_size: int | None = None, worker_id: str | None = None) -> dict:
    """Execute one complete scheduler tick (scheduled emails -> follow-ups -> automations -> notification emails)."""
    sched_result = process_due_scheduled_emails_task(batch_size=batch_size, worker_id=worker_id)
    followup_result = scan_due_followups_task(batch_size=batch_size or 50)
    auto_result = process_due_automations_task(batch_size=batch_size or 25, worker_id=worker_id)
    notif_email_result = retry_notification_emails_task(batch_size=batch_size or 25)
    return {
        "scheduled_emails": sched_result,
        "follow_ups": followup_result,
        "automations": auto_result,
        "notification_emails": notif_email_result,
        "celery_available": CELERY_AVAILABLE,
    }
