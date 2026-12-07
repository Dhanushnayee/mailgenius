"""Lightweight, maintainable background task runner for Phase 15 Gmail synchronization.

MailGenius AI introduces Celery/Redis in Phase 18. For Phase 15, this module provides
a bounded `ThreadPoolExecutor` runner (`GMAIL_SYNC_EXECUTION_MODE=thread`) and a
deterministic synchronous mode (`GMAIL_SYNC_EXECUTION_MODE=sync`) with per-account
deduplication, DB lock protection, retry handling for transient errors, and zero
retry on permanent authorization failures.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.utils import timezone

from apps.gmail.constants import GmailSyncRunStatus, GmailSyncRunType, GmailSyncStatus
from apps.gmail.exceptions import (
    GmailIntegrationError,
    GmailReauthorizationRequiredError,
    GmailScopeRequiredError,
    GmailSyncInProgressError,
)
from apps.gmail.models import GmailSyncRun, GmailSyncState
from apps.gmail.services.draft_sync_service import GmailDraftSyncService
from apps.gmail.services.label_service import GmailLabelService
from apps.gmail.services.sync_engine import GmailSyncEngine
from apps.integrations.services.account_service import GoogleAccountService

logger = logging.getLogger("mailgenius.gmail.tasks")

_EXECUTOR_LOCK = threading.Lock()
_EXECUTOR: ThreadPoolExecutor | None = None
_ACTIVE_ACCOUNT_TASKS: set[str] = set()


def _get_executor() -> ThreadPoolExecutor:
    global _EXECUTOR
    with _EXECUTOR_LOCK:
        if _EXECUTOR is None:
            max_workers = max(1, min(int(getattr(settings, "GMAIL_SYNC_MAX_WORKERS", 2) or 2), 8))
            _EXECUTOR = ThreadPoolExecutor(
                max_workers=max_workers,
                thread_name_prefix="mg-gmail-sync",
            )
        return _EXECUTOR


def _get_user(user_or_id):
    User = get_user_model()
    if isinstance(user_or_id, User):
        return user_or_id
    return User.objects.filter(id=user_or_id, is_active=True).first()


def _run_with_db_cleanup(task_key: str, fn, *args, **kwargs):
    try:
        close_old_connections()
        return fn(*args, **kwargs)
    except (GmailReauthorizationRequiredError, GmailScopeRequiredError) as exc:
        # Permanent auth failure: do not retry
        logger.info("gmail_task_permanent_auth_error task=%s code=%s", task_key, exc.code)
        return {"status": "reauthorization_required", "code": exc.code}
    except GmailSyncInProgressError as exc:
        logger.info("gmail_task_already_running task=%s", task_key)
        return {"status": "already_running", "code": exc.code}
    except GmailIntegrationError as exc:
        logger.warning("gmail_task_failed task=%s code=%s", task_key, exc.code)
        return {"status": "failed", "code": exc.code}
    except Exception:
        logger.exception("gmail_task_unexpected_error task=%s", task_key)
        return {"status": "failed", "code": "unexpected_error"}
    finally:
        with _EXECUTOR_LOCK:
            _ACTIVE_ACCOUNT_TASKS.discard(task_key)
        close_old_connections()


def dispatch_gmail_task(task_fn, *, user_id, task_name: str, **kwargs) -> dict:
    """Dispatch a Gmail background task according to `GMAIL_SYNC_EXECUTION_MODE`."""
    mode = str(getattr(settings, "GMAIL_SYNC_EXECUTION_MODE", "thread") or "thread").strip().lower()
    task_key = f"{task_name}:{user_id}"

    if mode == "sync":
        result = task_fn(user_id=user_id, **kwargs)
        return {"dispatched": True, "mode": "sync", "task": task_name, "result": result}

    with _EXECUTOR_LOCK:
        if task_key in _ACTIVE_ACCOUNT_TASKS:
            raise GmailSyncInProgressError()
        _ACTIVE_ACCOUNT_TASKS.add(task_key)

    executor = _get_executor()
    executor.submit(_run_with_db_cleanup, task_key, task_fn, user_id=user_id, **kwargs)
    return {"dispatched": True, "mode": "thread", "task": task_name}


def initial_gmail_sync(
    *,
    user_id,
    sync_config: dict | None = None,
    triggered_by: str = "user",
    ip_address: str | None = None,
    engine: GmailSyncEngine | None = None,
) -> dict:
    """User-scoped initial selective Gmail synchronization task."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}
    svc = engine or GmailSyncEngine()
    return svc.run_initial_sync(
        user=user,
        sync_config=sync_config,
        triggered_by=triggered_by,
        run_type=GmailSyncRunType.INITIAL,
        ip_address=ip_address,
    )


def incremental_gmail_sync(
    *,
    user_id,
    triggered_by: str = "user",
    ip_address: str | None = None,
    engine: GmailSyncEngine | None = None,
) -> dict:
    """User-scoped incremental history-based Gmail synchronization task."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}
    svc = engine or GmailSyncEngine()
    return svc.run_incremental_sync(
        user=user,
        triggered_by=triggered_by,
        ip_address=ip_address,
    )


def sync_gmail_labels(*, user_id, engine: GmailSyncEngine | None = None) -> dict:
    """User-scoped Gmail label refresh task."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}
    svc = engine or GmailSyncEngine()
    connection = svc.require_authorized_connection(user)
    client = svc._build_client(user=user, connection=connection)
    return GmailLabelService().sync_labels(client=client, fetch_details=False)


def sync_gmail_drafts(*, user_id, engine: GmailSyncEngine | None = None) -> dict:
    """User-scoped read-only Gmail draft synchronization task."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}
    svc = engine or GmailSyncEngine()
    connection = svc.require_authorized_connection(user)
    client = svc._build_client(user=user, connection=connection)
    return GmailDraftSyncService().sync_drafts(client=client)


def refresh_gmail_connection(*, user_id, account_service: GoogleAccountService | None = None) -> dict:
    """User-scoped credential verification task reusing Phase 14 GoogleAccountService."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}
    svc = account_service or GoogleAccountService()
    connection = svc.verify_connection(user)
    return {
        "status": connection.connection_status,
        "google_email": connection.google_email,
    }


def recover_failed_gmail_sync(*, user_id=None, engine: GmailSyncEngine | None = None) -> dict:
    """Release stale sync locks after server restart and optionally retry a user's failed sync."""
    lock_timeout = int(getattr(settings, "GMAIL_SYNC_LOCK_TIMEOUT_SECONDS", 900) or 900)
    now = timezone.now()
    stale_before = now - timedelta(seconds=lock_timeout)

    stale_qs = GmailSyncState.objects.filter(
        is_locked=True,
        lock_acquired_at__lte=stale_before,
    )
    if user_id is not None:
        stale_qs = stale_qs.filter(user_id=user_id)

    stale_ids = list(stale_qs.values_list("id", flat=True))
    recovered_locks = 0
    if stale_ids:
        GmailSyncRun.objects.filter(
            sync_state_id__in=stale_ids,
            status=GmailSyncRunStatus.RUNNING,
        ).update(
            status=GmailSyncRunStatus.FAILED,
            completed_at=now,
            error_code="server_restart_recovery",
            error_message="Interrupted sync was safely recovered.",
            updated_at=now,
        )
        recovered_locks = GmailSyncState.objects.filter(id__in=stale_ids).update(
            is_locked=False,
            lock_acquired_at=None,
            locked_by="",
            sync_status=GmailSyncStatus.FAILED,
            last_error_code="server_restart_recovery",
            last_error_message="Synchronization was interrupted; click Refresh to resume.",
            updated_at=now,
        )

    restarted = False
    if user_id is not None:
        user = _get_user(user_id)
        if user:
            svc = engine or GmailSyncEngine()
            svc.run_incremental_sync(user=user, triggered_by="recovery")
            restarted = True

    return {
        "recovered_locks": recovered_locks,
        "restarted": restarted,
    }


# ---- Phase 16 Background Tasks (Reusing Phase 15 Lightweight Runner; Never Auto-Resends) ----


def process_email_attachments(*, user_id, attachment_ids: list[str] | None = None) -> dict:
    """Verify integrity and readability of user-owned outgoing attachments before send."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}

    from apps.gmail.services.attachment_service import GmailAttachmentService

    svc = GmailAttachmentService()
    _, _, metadata = svc.resolve_owned_attachments_for_send(
        user=user,
        attachment_ids=attachment_ids or [],
        load_bytes=False,
    )
    return {
        "status": "verified",
        "attachment_count": len(metadata),
        "total_bytes": sum(int(item.get("file_size") or 0) for item in metadata),
    }


def reconcile_uncertain_send(*, user_id, attempt_id, send_service=None) -> dict:
    """Strictly read-only reconciliation task for an uncertain (`unknown`) Gmail send attempt.

    NEVER submits a second send request or automatically resends.
    """
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}

    from apps.gmail.services.send_service import GmailSendService

    svc = send_service or GmailSendService()
    return svc.reconcile_send_attempt(user=user, attempt_id=attempt_id)


def cleanup_temporary_attachments(*, user_id=None, attachment_service=None) -> dict:
    """Expire and remove abandoned temporary outgoing attachments past retention window."""
    from apps.gmail.services.attachment_service import GmailAttachmentService

    svc = attachment_service or GmailAttachmentService()
    return svc.cleanup_expired_temporary_attachments(user_id=user_id)


def reconcile_sent_gmail_message(
    *,
    user_id,
    provider_message_id: str,
    send_service=None,
) -> dict:
    """Link an accepted Phase 16 EmailSendAttempt with its Phase 15 synced GmailMessage."""
    user = _get_user(user_id)
    if not user:
        return {"status": "skipped", "reason": "user_not_found"}

    from apps.gmail.services.send_service import GmailSendService

    account_svc = GoogleAccountService()
    connection = account_svc.get_active_connection(user)
    if not connection:
        return {"status": "skipped", "reason": "no_active_connection"}

    svc = send_service or GmailSendService()
    linked = svc.link_synced_gmail_messages(
        user=user,
        connection=connection,
        gmail_message_ids=[provider_message_id],
    )
    return {"status": "completed", "linked_count": linked}

