"""Reliable Gmail initial, selective, incremental, and recovery synchronization engine.

Key guarantees:
- Per-account DB row-locked concurrency control (`select_for_update`) preventing concurrent syncs.
- Automatic stale-lock recovery after `GMAIL_SYNC_LOCK_TIMEOUT_SECONDS` (safe server restart recovery).
- Never holds open DB transactions across outbound Gmail API requests.
- Supports selective initial sync (`inbox_only`, `inbox_and_starred`, `selected_labels`, `recent_days`, `max_messages`).
- Uses Gmail History API (`users.history.list`) for incremental updates and automatically falls back
  to controlled recovery resync on expired history IDs (HTTP 404).
- Never marks a synchronization run as completed if items failed or an error occurred.
- Honors pause requests between batches cleanly without losing progress.
"""

from __future__ import annotations

import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.constants import AuditAction
from apps.accounts.services.audit_service import record_audit_event
from apps.gmail.constants import (
    GmailDraftSyncStatus,
    GmailSyncRunStatus,
    GmailSyncRunType,
    GmailSyncStatus,
)
from apps.gmail.exceptions import (
    GmailConnectionRequiredError,
    GmailHistoryExpiredError,
    GmailIntegrationError,
    GmailNotFoundError,
    GmailReauthorizationRequiredError,
    GmailScopeRequiredError,
    GmailSyncInProgressError,
)
from apps.gmail.helpers import (
    build_gmail_list_params_for_sync,
    validate_selective_sync_config,
)
from apps.gmail.models import (
    GmailDraftMapping,
    GmailLabel,
    GmailMessage,
    GmailSyncRun,
    GmailSyncState,
    GmailThread,
)
from apps.gmail.services.api_client import GmailAPIClient
from apps.gmail.services.draft_sync_service import GmailDraftSyncService
from apps.gmail.services.label_service import GmailLabelService
from apps.gmail.services.message_service import GmailMessageService
from apps.gmail.services.thread_service import GmailThreadService
from apps.integrations.constants import ConnectionStatus
from apps.integrations.helpers import has_gmail_readonly_scope
from apps.integrations.services.account_service import GoogleAccountService
from apps.integrations.services.token_service import GoogleTokenService

logger = logging.getLogger("mailgenius.gmail.sync_engine")


class GmailSyncEngine:
    """Coordinates read-only Gmail synchronization lifecycle, locking, and status reporting."""

    def __init__(
        self,
        *,
        account_service: GoogleAccountService | None = None,
        token_service: GoogleTokenService | None = None,
        label_service: GmailLabelService | None = None,
        message_service: GmailMessageService | None = None,
        thread_service: GmailThreadService | None = None,
        draft_service: GmailDraftSyncService | None = None,
        http_client=None,
        client_factory=None,
    ):
        self.http_client = http_client
        self.token_service = token_service or GoogleTokenService(http_client=http_client)
        self.account_service = account_service or GoogleAccountService(
            token_service=self.token_service,
            http_client=http_client,
        )
        self.label_service = label_service or GmailLabelService()
        self.message_service = message_service or GmailMessageService()
        self.thread_service = thread_service or GmailThreadService(
            message_service=self.message_service
        )
        self.draft_service = draft_service or GmailDraftSyncService()
        self.client_factory = client_factory

    def _build_client(self, *, user, connection) -> GmailAPIClient:
        if self.client_factory is not None:
            return self.client_factory(user=user, connection=connection)
        return GmailAPIClient(
            user=user,
            connection=connection,
            token_service=self.token_service,
            account_service=self.account_service,
            http_client=self.http_client,
        )

    def require_authorized_connection(self, user):
        """Return active Google connection after verifying user ownership and gmail.readonly scope."""
        connection = self.account_service.get_active_connection(user)
        if not connection or not connection.is_active:
            raise GmailConnectionRequiredError()
        if connection.connection_status in {
            ConnectionStatus.REVOKED,
            ConnectionStatus.EXPIRED,
            ConnectionStatus.REAUTHORIZATION_REQUIRED,
        }:
            raise GmailReauthorizationRequiredError()
        if connection.connection_status != ConnectionStatus.CONNECTED:
            raise GmailConnectionRequiredError()
        if not has_gmail_readonly_scope(connection.granted_scopes):
            raise GmailScopeRequiredError()
        return connection

    def get_or_create_sync_state(self, *, user, connection) -> GmailSyncState:
        default_cfg = validate_selective_sync_config(
            {},
            default_window_days=getattr(settings, "GMAIL_SYNC_DEFAULT_WINDOW_DAYS", 30),
            default_max_messages=getattr(settings, "GMAIL_SYNC_DEFAULT_MAX_MESSAGES", 100),
            max_messages_limit=getattr(settings, "GMAIL_SYNC_MAX_MESSAGES_LIMIT", 500),
        )
        state, _ = GmailSyncState.objects.get_or_create(
            google_connection=connection,
            defaults={
                "user": user,
                "gmail_email_address": connection.google_email or "",
                "sync_config": default_cfg,
            },
        )
        return state

    def _acquire_sync_lock(self, *, user, connection, worker_id: str) -> GmailSyncState:
        """Atomically acquire per-account lock, recovering stale locks after timeout."""
        lock_timeout = int(getattr(settings, "GMAIL_SYNC_LOCK_TIMEOUT_SECONDS", 900) or 900)
        now = timezone.now()
        stale_before = now - timedelta(seconds=lock_timeout)

        with transaction.atomic():
            state = self.get_or_create_sync_state(user=user, connection=connection)
            locked_state = (
                GmailSyncState.objects.select_for_update()
                .filter(id=state.id, user=user)
                .first()
            )
            if locked_state.is_locked:
                if locked_state.lock_acquired_at and locked_state.lock_acquired_at > stale_before:
                    raise GmailSyncInProgressError()
                logger.warning(
                    "gmail_sync_recovering_stale_lock user_id=%s state_id=%s",
                    user.id,
                    locked_state.id,
                )
                GmailSyncRun.objects.filter(
                    sync_state=locked_state,
                    status=GmailSyncRunStatus.RUNNING,
                ).update(
                    status=GmailSyncRunStatus.FAILED,
                    completed_at=now,
                    error_code="stale_lock_recovered",
                    error_message="Previous synchronization was interrupted and recovered automatically.",
                    updated_at=now,
                )

            locked_state.is_locked = True
            locked_state.lock_acquired_at = now
            locked_state.locked_by = worker_id[:64]
            locked_state.sync_status = GmailSyncStatus.RUNNING
            locked_state.last_sync_started_at = now
            locked_state.last_error_code = ""
            locked_state.last_error_message = ""
            locked_state.save(
                update_fields=[
                    "is_locked",
                    "lock_acquired_at",
                    "locked_by",
                    "sync_status",
                    "last_sync_started_at",
                    "last_error_code",
                    "last_error_message",
                    "updated_at",
                ]
            )
            return locked_state

    def _release_sync_lock(self, state_id, *, worker_id: str) -> None:
        GmailSyncState.objects.filter(id=state_id, locked_by=worker_id).update(
            is_locked=False,
            lock_acquired_at=None,
            locked_by="",
            updated_at=timezone.now(),
        )

    def _is_sync_paused(self, state_id) -> bool:
        row = GmailSyncState.objects.filter(id=state_id).values("sync_status", "automatic_sync_enabled").first()
        if not row:
            return True
        return row["sync_status"] == GmailSyncStatus.PAUSED

    def _refresh_local_counts(self, state: GmailSyncState) -> dict:
        msg_count = GmailMessage.objects.filter(
            user=state.user,
            google_connection=state.google_connection,
            is_deleted=False,
        ).count()
        thread_count = GmailThread.objects.filter(
            user=state.user,
            google_connection=state.google_connection,
            is_deleted=False,
            message_count__gt=0,
        ).count()
        label_count = GmailLabel.objects.filter(
            user=state.user,
            google_connection=state.google_connection,
            is_deleted=False,
        ).count()
        draft_count = (
            GmailDraftMapping.objects.filter(
                user=state.user,
                google_connection=state.google_connection,
            )
            .exclude(sync_status=GmailDraftSyncStatus.DELETED_ON_PROVIDER)
            .count()
        )
        return {
            "synced_messages_count": msg_count,
            "synced_threads_count": thread_count,
            "synced_labels_count": label_count,
            "synced_drafts_count": draft_count,
        }

    def run_initial_sync(
        self,
        *,
        user,
        sync_config: dict | None = None,
        triggered_by: str = "user",
        run_type: str = GmailSyncRunType.INITIAL,
        ip_address: str | None = None,
    ) -> dict:
        """Execute a controlled, selective initial (or recovery) Gmail synchronization."""
        connection = self.require_authorized_connection(user)
        validated_cfg = validate_selective_sync_config(
            sync_config,
            default_window_days=getattr(settings, "GMAIL_SYNC_DEFAULT_WINDOW_DAYS", 30),
            default_max_messages=getattr(settings, "GMAIL_SYNC_DEFAULT_MAX_MESSAGES", 100),
            max_messages_limit=getattr(settings, "GMAIL_SYNC_MAX_MESSAGES_LIMIT", 500),
        )
        worker_id = f"sync-{uuid.uuid4().hex[:16]}"
        state = self._acquire_sync_lock(user=user, connection=connection, worker_id=worker_id)
        now = timezone.now()

        state.sync_config = validated_cfg
        state.progress_percent = 5
        state.save(update_fields=["sync_config", "progress_percent", "updated_at"])

        sync_run = GmailSyncRun.objects.create(
            user=user,
            google_connection=connection,
            sync_state=state,
            run_type=run_type,
            status=GmailSyncRunStatus.RUNNING,
            triggered_by=triggered_by[:32],
            sync_config_snapshot=validated_cfg,
            start_history_id=state.last_history_id or "",
            started_at=now,
        )

        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SYNC_STARTED,
            ip_address=ip_address,
            metadata={"run_type": run_type, "connection_id": str(connection.id)},
        )

        try:
            client = self._build_client(user=user, connection=connection)

            # 1. Fetch Gmail profile metadata + starting historyId
            profile = client.get_profile()
            history_id = profile.get("history_id") or state.last_history_id or ""
            state.gmail_email_address = profile.get("email_address") or connection.google_email
            state.profile_messages_total = profile.get("messages_total", 0)
            state.profile_threads_total = profile.get("threads_total", 0)
            state.progress_percent = 15
            state.save(
                update_fields=[
                    "gmail_email_address",
                    "profile_messages_total",
                    "profile_threads_total",
                    "progress_percent",
                    "updated_at",
                ]
            )

            # 2. Sync labels
            label_result = self.label_service.sync_labels(client=client, fetch_details=False)
            sync_run.labels_synced = label_result["labels_synced"]
            state.progress_percent = 25
            state.save(update_fields=["progress_percent", "updated_at"])

            # 3. Collect controlled batch of message IDs honoring selective sync parameters
            list_params = build_gmail_list_params_for_sync(validated_cfg)
            max_messages = validated_cfg["max_messages"]
            batch_size = max(5, min(int(getattr(settings, "GMAIL_SYNC_BATCH_SIZE", 25) or 25), 50))

            message_ids: list[str] = []
            seen_msg_ids: set[str] = set()
            page_token: str | None = None

            while len(message_ids) < max_messages:
                if self._is_sync_paused(state.id):
                    return self._finalize_paused_run(state, sync_run, worker_id)

                remaining = max_messages - len(message_ids)
                listing = client.list_messages(
                    q=list_params.get("q", ""),
                    label_ids=list_params.get("labelIds"),
                    max_results=min(batch_size, remaining),
                    page_token=page_token,
                    include_spam_trash=(list_params.get("includeSpamTrash") == "true"),
                )
                for stub in listing.get("messages") or []:
                    mid = str(stub.get("id") or "").strip() if isinstance(stub, dict) else ""
                    if mid and mid not in seen_msg_ids:
                        seen_msg_ids.add(mid)
                        message_ids.append(mid)
                        if len(message_ids) >= max_messages:
                            break
                page_token = listing.get("nextPageToken")
                if not page_token or not (listing.get("messages") or []):
                    break

            # 4. Fetch message details in controlled batches & persist outside API I/O transactions
            total_to_fetch = len(message_ids)
            all_affected_threads: set[str] = set()
            total_fetched = 0
            total_upserted = 0
            failed_items = 0

            for idx in range(0, total_to_fetch, batch_size):
                if self._is_sync_paused(state.id):
                    return self._finalize_paused_run(state, sync_run, worker_id)

                chunk = message_ids[idx : idx + batch_size]
                raw_batch: list[dict] = []
                for mid in chunk:
                    try:
                        raw_msg = client.get_message(mid, fmt="full")
                        if isinstance(raw_msg, dict) and raw_msg.get("id"):
                            raw_batch.append(raw_msg)
                            total_fetched += 1
                    except GmailNotFoundError:
                        continue
                    except (GmailReauthorizationRequiredError, GmailScopeRequiredError):
                        raise
                    except Exception:
                        failed_items += 1
                        logger.warning("gmail_message_fetch_failed message_id=%s", mid[:32])

                upserted, affected_threads = self.message_service.upsert_parsed_messages(
                    user=user,
                    connection=connection,
                    raw_messages=raw_batch,
                )
                total_upserted += upserted
                all_affected_threads.update(affected_threads)

                if total_to_fetch > 0:
                    pct = 25 + int(((idx + len(chunk)) / total_to_fetch) * 55)
                    state.progress_percent = min(80, max(25, pct))
                    state.save(update_fields=["progress_percent", "updated_at"])

            # 5. Rebuild thread aggregates chronologically
            threads_upserted = self.thread_service.rebuild_threads(
                user=user,
                connection=connection,
                gmail_thread_ids=all_affected_threads,
            )
            state.progress_percent = 90
            state.save(update_fields=["progress_percent", "updated_at"])

            # 6. Sync Gmail drafts read-only if enabled
            drafts_synced = 0
            if validated_cfg.get("include_drafts", True):
                draft_result = self.draft_service.sync_drafts(client=client)
                drafts_synced = draft_result["drafts_synced"]
                failed_items += draft_result["failed_items"]

            completed_at = timezone.now()
            counts = self._refresh_local_counts(state)

            # Never mark synchronization as completed if items failed partially
            if failed_items > 0:
                sync_run.status = GmailSyncRunStatus.FAILED
                sync_run.messages_fetched = total_fetched
                sync_run.messages_upserted = total_upserted
                sync_run.threads_upserted = threads_upserted
                sync_run.drafts_synced = drafts_synced
                sync_run.failed_items_count = failed_items
                sync_run.end_history_id = history_id
                sync_run.completed_at = completed_at
                sync_run.error_code = "partial_sync_failure"
                sync_run.error_message = (
                    f"{failed_items} Gmail item(s) could not be synchronized. Refresh to retry."
                )
                sync_run.save()

                state.sync_status = GmailSyncStatus.FAILED
                state.last_error_code = "partial_sync_failure"
                state.last_error_message = sync_run.error_message
                state.consecutive_failures = min(255, state.consecutive_failures + 1)
                state.synced_messages_count = counts["synced_messages_count"]
                state.synced_threads_count = counts["synced_threads_count"]
                state.synced_labels_count = counts["synced_labels_count"]
                state.synced_drafts_count = counts["synced_drafts_count"]
                state.save()

                record_audit_event(
                    user=user,
                    action=AuditAction.GMAIL_SYNC_FAILED,
                    ip_address=ip_address,
                    metadata={"run_type": run_type, "error_code": "partial_sync_failure"},
                )
                return self.build_sync_status_payload(user)

            # Full clean completion
            sync_run.status = GmailSyncRunStatus.COMPLETED
            sync_run.messages_fetched = total_fetched
            sync_run.messages_upserted = total_upserted
            sync_run.threads_upserted = threads_upserted
            sync_run.drafts_synced = drafts_synced
            sync_run.failed_items_count = 0
            sync_run.end_history_id = history_id
            sync_run.completed_at = completed_at
            sync_run.save()

            state.sync_status = GmailSyncStatus.COMPLETED
            state.initial_sync_completed = True
            if history_id:
                state.last_history_id = history_id
            state.progress_percent = 100
            state.last_sync_completed_at = completed_at
            state.last_error_code = ""
            state.last_error_message = ""
            state.consecutive_failures = 0
            state.synced_messages_count = counts["synced_messages_count"]
            state.synced_threads_count = counts["synced_threads_count"]
            state.synced_labels_count = counts["synced_labels_count"]
            state.synced_drafts_count = counts["synced_drafts_count"]
            state.save()

            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_SYNC_COMPLETED,
                ip_address=ip_address,
                metadata={
                    "run_type": run_type,
                    "messages_upserted": total_upserted,
                    "threads_upserted": threads_upserted,
                    "drafts_synced": drafts_synced,
                },
            )
            try:
                from apps.automation.constants import AutomationTriggerType
                from apps.automation.services.automation_service import EmailAutomationService

                EmailAutomationService().dispatch_trigger_event(
                    user=user,
                    trigger_type=AutomationTriggerType.GMAIL_SYNC_COMPLETED.value,
                    event_id=f"sync:{sync_run.id}",
                    event_context={
                        "run_type": str(run_type),
                        "new_messages_count": int(total_upserted or 0),
                        "threads_upserted": int(threads_upserted or 0),
                    },
                )
            except Exception:
                pass
            return self.build_sync_status_payload(user)

        except Exception as exc:
            self._handle_sync_exception(
                user=user,
                state=state,
                sync_run=sync_run,
                exc=exc,
                run_type=run_type,
                ip_address=ip_address,
            )
            raise
        finally:
            self._release_sync_lock(state.id, worker_id=worker_id)

    def run_incremental_sync(
        self,
        *,
        user,
        triggered_by: str = "user",
        ip_address: str | None = None,
    ) -> dict:
        """Apply incremental Gmail changes via `users.history.list` with automatic 404 recovery."""
        connection = self.require_authorized_connection(user)
        existing_state = self.get_or_create_sync_state(user=user, connection=connection)

        if not existing_state.initial_sync_completed or not (existing_state.last_history_id or "").strip():
            return self.run_initial_sync(
                user=user,
                sync_config=existing_state.sync_config,
                triggered_by=triggered_by,
                run_type=GmailSyncRunType.INITIAL,
                ip_address=ip_address,
            )

        worker_id = f"inc-{uuid.uuid4().hex[:16]}"
        state = self._acquire_sync_lock(user=user, connection=connection, worker_id=worker_id)
        now = timezone.now()
        start_history_id = state.last_history_id

        sync_run = GmailSyncRun.objects.create(
            user=user,
            google_connection=connection,
            sync_state=state,
            run_type=GmailSyncRunType.INCREMENTAL,
            status=GmailSyncRunStatus.RUNNING,
            triggered_by=triggered_by[:32],
            sync_config_snapshot=state.sync_config or {},
            start_history_id=start_history_id,
            started_at=now,
        )

        trigger_recovery = False
        try:
            client = self._build_client(user=user, connection=connection)

            added_or_changed_ids: set[str] = set()
            deleted_ids: set[str] = set()
            latest_history_id = start_history_id
            page_token: str | None = None

            while True:
                if self._is_sync_paused(state.id):
                    return self._finalize_paused_run(state, sync_run, worker_id)

                hist_resp = client.list_history(
                    start_history_id=start_history_id,
                    page_token=page_token,
                )
                if hist_resp.get("historyId"):
                    latest_history_id = str(hist_resp["historyId"]).strip()[:64]

                for record in hist_resp.get("history") or []:
                    if not isinstance(record, dict):
                        continue
                    for item in record.get("messagesAdded") or []:
                        mid = str((item.get("message") or {}).get("id") or "").strip()
                        if mid:
                            added_or_changed_ids.add(mid)
                            deleted_ids.discard(mid)
                    for item in record.get("labelsAdded") or []:
                        mid = str((item.get("message") or {}).get("id") or "").strip()
                        if mid:
                            added_or_changed_ids.add(mid)
                    for item in record.get("labelsRemoved") or []:
                        mid = str((item.get("message") or {}).get("id") or "").strip()
                        if mid:
                            added_or_changed_ids.add(mid)
                    for item in record.get("messagesDeleted") or []:
                        mid = str((item.get("message") or {}).get("id") or "").strip()
                        if mid:
                            deleted_ids.add(mid)
                            added_or_changed_ids.discard(mid)

                page_token = hist_resp.get("nextPageToken")
                if not page_token:
                    break

            # Refresh labels & process added/modified messages
            label_result = self.label_service.sync_labels(client=client, fetch_details=False)
            affected_threads: set[str] = set()
            total_fetched = 0
            total_upserted = 0
            failed_items = 0

            raw_batch: list[dict] = []
            for mid in sorted(added_or_changed_ids):
                try:
                    raw_msg = client.get_message(mid, fmt="full")
                    if isinstance(raw_msg, dict) and raw_msg.get("id"):
                        raw_batch.append(raw_msg)
                        total_fetched += 1
                except GmailNotFoundError:
                    deleted_ids.add(mid)
                except (GmailReauthorizationRequiredError, GmailScopeRequiredError):
                    raise
                except Exception:
                    failed_items += 1

            if raw_batch:
                upserted, threads_from_upserts = self.message_service.upsert_parsed_messages(
                    user=user,
                    connection=connection,
                    raw_messages=raw_batch,
                )
                total_upserted += upserted
                affected_threads.update(threads_from_upserts)

            deleted_count, threads_from_deletes = self.message_service.mark_messages_deleted(
                user=user,
                connection=connection,
                gmail_message_ids=deleted_ids,
            )
            affected_threads.update(threads_from_deletes)

            threads_upserted = self.thread_service.rebuild_threads(
                user=user,
                connection=connection,
                gmail_thread_ids=affected_threads,
            )

            drafts_synced = 0
            if (state.sync_config or {}).get("include_drafts", True):
                draft_result = self.draft_service.sync_drafts(client=client)
                drafts_synced = draft_result["drafts_synced"]
                failed_items += draft_result["failed_items"]

            completed_at = timezone.now()
            counts = self._refresh_local_counts(state)

            if failed_items > 0:
                sync_run.status = GmailSyncRunStatus.FAILED
                sync_run.messages_fetched = total_fetched
                sync_run.messages_upserted = total_upserted
                sync_run.messages_deleted = deleted_count
                sync_run.threads_upserted = threads_upserted
                sync_run.labels_synced = label_result["labels_synced"]
                sync_run.drafts_synced = drafts_synced
                sync_run.failed_items_count = failed_items
                sync_run.end_history_id = start_history_id  # Do NOT advance cursor on partial failure
                sync_run.completed_at = completed_at
                sync_run.error_code = "partial_incremental_failure"
                sync_run.error_message = (
                    f"{failed_items} incremental update(s) failed; retry to re-sync cleanly."
                )
                sync_run.save()

                state.sync_status = GmailSyncStatus.FAILED
                state.last_error_code = "partial_incremental_failure"
                state.last_error_message = sync_run.error_message
                state.consecutive_failures = min(255, state.consecutive_failures + 1)
                state.synced_messages_count = counts["synced_messages_count"]
                state.synced_threads_count = counts["synced_threads_count"]
                state.synced_labels_count = counts["synced_labels_count"]
                state.synced_drafts_count = counts["synced_drafts_count"]
                state.save()
                return self.build_sync_status_payload(user)

            sync_run.status = GmailSyncRunStatus.COMPLETED
            sync_run.messages_fetched = total_fetched
            sync_run.messages_upserted = total_upserted
            sync_run.messages_deleted = deleted_count
            sync_run.threads_upserted = threads_upserted
            sync_run.labels_synced = label_result["labels_synced"]
            sync_run.drafts_synced = drafts_synced
            sync_run.failed_items_count = 0
            sync_run.end_history_id = latest_history_id
            sync_run.completed_at = completed_at
            sync_run.save()

            state.sync_status = GmailSyncStatus.COMPLETED
            if latest_history_id:
                state.last_history_id = latest_history_id
            state.progress_percent = 100
            state.last_sync_completed_at = completed_at
            state.last_incremental_sync_at = completed_at
            state.last_error_code = ""
            state.last_error_message = ""
            state.consecutive_failures = 0
            state.synced_messages_count = counts["synced_messages_count"]
            state.synced_threads_count = counts["synced_threads_count"]
            state.synced_labels_count = counts["synced_labels_count"]
            state.synced_drafts_count = counts["synced_drafts_count"]
            state.save()

            record_audit_event(
                user=user,
                action=AuditAction.GMAIL_SYNC_COMPLETED,
                ip_address=ip_address,
                metadata={
                    "run_type": GmailSyncRunType.INCREMENTAL,
                    "messages_upserted": total_upserted,
                    "messages_deleted": deleted_count,
                },
            )
            try:
                from apps.automation.constants import AutomationTriggerType
                from apps.automation.services.automation_service import EmailAutomationService

                EmailAutomationService().dispatch_trigger_event(
                    user=user,
                    trigger_type=AutomationTriggerType.GMAIL_SYNC_COMPLETED.value,
                    event_id=f"sync:{sync_run.id}",
                    event_context={
                        "run_type": str(GmailSyncRunType.INCREMENTAL),
                        "new_messages_count": int(total_upserted or 0),
                        "messages_deleted": int(deleted_count or 0),
                    },
                )
            except Exception:
                pass
            return self.build_sync_status_payload(user)

        except GmailHistoryExpiredError:
            logger.info("gmail_history_expired_fallback_recovery user_id=%s", user.id)
            sync_run.status = GmailSyncRunStatus.CANCELLED
            sync_run.completed_at = timezone.now()
            sync_run.error_code = "gmail_history_expired"
            sync_run.error_message = "History cursor expired; falling back to controlled resynchronization."
            sync_run.save()
            trigger_recovery = True
        except Exception as exc:
            self._handle_sync_exception(
                user=user,
                state=state,
                sync_run=sync_run,
                exc=exc,
                run_type=GmailSyncRunType.INCREMENTAL,
                ip_address=ip_address,
            )
            raise
        finally:
            self._release_sync_lock(state.id, worker_id=worker_id)

        if trigger_recovery:
            return self.run_initial_sync(
                user=user,
                sync_config=state.sync_config,
                triggered_by=triggered_by,
                run_type=GmailSyncRunType.RECOVERY,
                ip_address=ip_address,
            )
        return self.build_sync_status_payload(user)

    def _finalize_paused_run(self, state: GmailSyncState, sync_run: GmailSyncRun, worker_id: str) -> dict:
        now = timezone.now()
        sync_run.status = GmailSyncRunStatus.CANCELLED
        sync_run.completed_at = now
        sync_run.error_code = "sync_paused_by_user"
        sync_run.error_message = "Synchronization paused by user."
        sync_run.save()
        self._release_sync_lock(state.id, worker_id=worker_id)
        return self.build_sync_status_payload(state.user)

    def _handle_sync_exception(
        self,
        *,
        user,
        state: GmailSyncState,
        sync_run: GmailSyncRun,
        exc: Exception,
        run_type: str,
        ip_address: str | None = None,
    ) -> None:
        now = timezone.now()
        error_code = getattr(exc, "code", "gmail_sync_failed")[:64]
        safe_message = (
            exc.message
            if isinstance(exc, GmailIntegrationError)
            else "Gmail synchronization failed unexpectedly. Please try again."
        )[:255]

        sync_run.status = GmailSyncRunStatus.FAILED
        sync_run.completed_at = now
        sync_run.error_code = error_code
        sync_run.error_message = safe_message
        sync_run.save()

        next_status = (
            GmailSyncStatus.REAUTHORIZATION_REQUIRED
            if isinstance(exc, (GmailReauthorizationRequiredError, GmailScopeRequiredError))
            else GmailSyncStatus.FAILED
        )
        state.sync_status = next_status
        state.last_error_code = error_code
        state.last_error_message = safe_message
        state.consecutive_failures = min(255, state.consecutive_failures + 1)
        state.save(
            update_fields=[
                "sync_status",
                "last_error_code",
                "last_error_message",
                "consecutive_failures",
                "updated_at",
            ]
        )

        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SYNC_FAILED,
            ip_address=ip_address,
            metadata={"run_type": run_type, "error_code": error_code},
        )

    def pause_sync(self, *, user, ip_address: str | None = None) -> dict:
        connection = self.require_authorized_connection(user)
        state = self.get_or_create_sync_state(user=user, connection=connection)
        state.automatic_sync_enabled = False
        state.sync_status = GmailSyncStatus.PAUSED
        state.save(update_fields=["automatic_sync_enabled", "sync_status", "updated_at"])
        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SYNC_PAUSED,
            ip_address=ip_address,
            metadata={"connection_id": str(connection.id)},
        )
        return self.build_sync_status_payload(user)

    def resume_sync(self, *, user, ip_address: str | None = None) -> dict:
        connection = self.require_authorized_connection(user)
        state = self.get_or_create_sync_state(user=user, connection=connection)
        state.automatic_sync_enabled = True
        if state.sync_status == GmailSyncStatus.PAUSED:
            state.sync_status = (
                GmailSyncStatus.COMPLETED
                if state.initial_sync_completed
                else GmailSyncStatus.NOT_STARTED
            )
        state.save(update_fields=["automatic_sync_enabled", "sync_status", "updated_at"])
        record_audit_event(
            user=user,
            action=AuditAction.GMAIL_SYNC_RESUMED,
            ip_address=ip_address,
            metadata={"connection_id": str(connection.id)},
        )
        return self.build_sync_status_payload(user)

    def build_sync_status_payload(self, user) -> dict:
        """Build safe, honest Gmail connection & synchronization status payload for UI."""
        connection = self.account_service.get_active_connection(user)
        sync_enabled = bool(getattr(settings, "GMAIL_SYNC_ENABLED", True))

        if not connection or not connection.is_active:
            return {
                "gmail_sync_enabled": sync_enabled,
                "google_connected": False,
                "gmail_authorized": False,
                "requires_reauthorization": False,
                "ui_state": "not_connected",
                "sync_status": GmailSyncStatus.DISCONNECTED,
                "google_email": None,
                "gmail_email_address": None,
                "initial_sync_completed": False,
                "automatic_sync_enabled": False,
                "is_syncing": False,
                "progress_percent": None,
                "sync_config": validate_selective_sync_config({}),
                "counts": {
                    "messages": 0,
                    "threads": 0,
                    "labels": 0,
                    "drafts": 0,
                    "profile_messages_total": 0,
                    "profile_threads_total": 0,
                },
                "last_sync_started_at": None,
                "last_sync_completed_at": None,
                "last_incremental_sync_at": None,
                "last_error_code": None,
                "last_error_message": None,
                "consecutive_failures": 0,
                "read_only_mode": True,
            }

        requires_reauth = bool(connection.requires_reauthorization)
        gmail_authorized = has_gmail_readonly_scope(connection.granted_scopes)
        state = GmailSyncState.objects.filter(
            user=user,
            google_connection=connection,
        ).first()

        if requires_reauth or (state and state.sync_status == GmailSyncStatus.REAUTHORIZATION_REQUIRED):
            ui_state = "reauthorization_required"
        elif not gmail_authorized:
            ui_state = "permission_required"
        elif not state or state.sync_status == GmailSyncStatus.NOT_STARTED:
            ui_state = "not_synchronized"
        elif state.sync_status in {GmailSyncStatus.QUEUED, GmailSyncStatus.RUNNING}:
            ui_state = "syncing"
        elif state.sync_status == GmailSyncStatus.PAUSED:
            ui_state = "paused"
        elif state.sync_status == GmailSyncStatus.FAILED:
            ui_state = "failed"
        else:
            ui_state = "completed"

        is_syncing = bool(
            state and state.sync_status in {GmailSyncStatus.QUEUED, GmailSyncStatus.RUNNING}
        )
        # Only report progress_percent while actually running (never fabricate progress)
        progress_percent = int(state.progress_percent) if (state and is_syncing) else None

        return {
            "gmail_sync_enabled": sync_enabled,
            "google_connected": connection.connection_status == ConnectionStatus.CONNECTED,
            "gmail_authorized": gmail_authorized,
            "requires_reauthorization": ui_state == "reauthorization_required",
            "ui_state": ui_state,
            "sync_status": state.sync_status if state else GmailSyncStatus.NOT_STARTED,
            "google_email": connection.google_email,
            "gmail_email_address": (
                (state.gmail_email_address if state and state.gmail_email_address else connection.google_email)
            ),
            "initial_sync_completed": bool(state.initial_sync_completed) if state else False,
            "automatic_sync_enabled": bool(state.automatic_sync_enabled) if state else True,
            "is_syncing": is_syncing,
            "progress_percent": progress_percent,
            "sync_config": (
                state.sync_config
                if state and state.sync_config
                else validate_selective_sync_config({})
            ),
            "counts": {
                "messages": int(state.synced_messages_count) if state else 0,
                "threads": int(state.synced_threads_count) if state else 0,
                "labels": int(state.synced_labels_count) if state else 0,
                "drafts": int(state.synced_drafts_count) if state else 0,
                "profile_messages_total": int(state.profile_messages_total) if state else 0,
                "profile_threads_total": int(state.profile_threads_total) if state else 0,
            },
            "last_sync_started_at": (
                state.last_sync_started_at.isoformat()
                if state and state.last_sync_started_at
                else None
            ),
            "last_sync_completed_at": (
                state.last_sync_completed_at.isoformat()
                if state and state.last_sync_completed_at
                else None
            ),
            "last_incremental_sync_at": (
                state.last_incremental_sync_at.isoformat()
                if state and state.last_incremental_sync_at
                else None
            ),
            "last_error_code": (state.last_error_code or None) if state else None,
            "last_error_message": (state.last_error_message or None) if state else None,
            "consecutive_failures": int(state.consecutive_failures) if state else 0,
            "read_only_mode": True,
        }

    def list_sync_history(self, *, user, limit: int = 20) -> list[dict]:
        connection = self.account_service.get_active_connection(user)
        if not connection:
            return []
        safe_limit = max(1, min(int(limit), 50))
        runs = GmailSyncRun.objects.filter(
            user=user,
            google_connection=connection,
        ).order_by("-started_at")[:safe_limit]

        return [
            {
                "id": str(run.id),
                "run_type": run.run_type,
                "status": run.status,
                "triggered_by": run.triggered_by,
                "messages_fetched": run.messages_fetched,
                "messages_upserted": run.messages_upserted,
                "messages_deleted": run.messages_deleted,
                "threads_upserted": run.threads_upserted,
                "labels_synced": run.labels_synced,
                "drafts_synced": run.drafts_synced,
                "failed_items_count": run.failed_items_count,
                "started_at": run.started_at.isoformat() if run.started_at else None,
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "error_code": run.error_code or None,
                "error_message": run.error_message or None,
            }
            for run in runs
        ]

    def get_gmail_profile_metadata(self, *, user) -> dict:
        """Return minimum safe Gmail profile metadata without triggering full mailbox sync."""
        connection = self.require_authorized_connection(user)
        state = self.get_or_create_sync_state(user=user, connection=connection)
        return {
            "gmail_email_address": state.gmail_email_address or connection.google_email,
            "google_display_name": connection.google_display_name or connection.google_email,
            "google_profile_picture_url": connection.google_profile_picture_url or "",
            "messages_total": int(state.profile_messages_total or 0),
            "threads_total": int(state.profile_threads_total or 0),
            "synced_messages_count": int(state.synced_messages_count or 0),
            "synced_threads_count": int(state.synced_threads_count or 0),
            "synced_labels_count": int(state.synced_labels_count or 0),
            "synced_drafts_count": int(state.synced_drafts_count or 0),
            "initial_sync_completed": bool(state.initial_sync_completed),
            "sync_status": state.sync_status,
            "read_only_scope_granted": True,
        }
