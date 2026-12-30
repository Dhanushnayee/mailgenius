"""Persistent durable background worker for Phase 18 scheduling, follow-ups, and automations.

Usage:
    # One-shot tick (ideal for cron, Kubernetes CronJob, or CI checks):
    python manage.py run_automation_worker --once

    # Continuous polling worker (ideal for systemd, Docker worker container, or Render worker):
    python manage.py run_automation_worker --poll-seconds 15 --batch-size 25
"""

import json
import signal
import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections, connections

from apps.automation.tasks import run_automation_tick


def _safe_close_old_connections() -> None:
    """Close stale connections only outside active transactions (safe inside Django TestCase)."""
    if any(getattr(conn, "in_atomic_block", False) for conn in connections.all()):
        return
    close_old_connections()


class Command(BaseCommand):
    help = "Run the durable PostgreSQL-backed Phase 18 email scheduling and automation worker."

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._stop_requested = False

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Process a single tick of due scheduled emails, follow-ups, and automations, then exit.",
        )
        parser.add_argument(
            "--poll-seconds",
            type=int,
            default=int(getattr(settings, "SCHEDULER_POLL_SECONDS", 15)),
            help="Seconds to sleep between polling ticks when running continuously (min 5).",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=int(getattr(settings, "SCHEDULER_BATCH_SIZE", 25)),
            help="Maximum due records claimed per tick.",
        )
        parser.add_argument(
            "--worker-id",
            type=str,
            default="",
            help="Optional explicit worker identifier recorded on atomic row leases.",
        )

    def _handle_signal(self, _signum, _frame):
        self._stop_requested = True
        self.stdout.write(self.style.WARNING("Shutdown signal received; finishing current tick..."))

    def handle(self, *args, **options):
        run_once = bool(options["once"])
        poll_seconds = max(5, int(options["poll_seconds"]))
        batch_size = max(1, min(int(options["batch_size"]), 200))
        worker_id = (options["worker_id"] or "").strip() or None

        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

        if run_once:
            _safe_close_old_connections()
            try:
                summary = run_automation_tick(batch_size=batch_size, worker_id=worker_id)
                self.stdout.write(json.dumps(summary, default=str))
            finally:
                _safe_close_old_connections()
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"Starting MailGenius automation worker (poll={poll_seconds}s, batch={batch_size})."
            )
        )
        while not self._stop_requested:
            _safe_close_old_connections()
            try:
                summary = run_automation_tick(batch_size=batch_size, worker_id=worker_id)
                claimed = summary["scheduled_emails"].get("claimed_count", 0)
                due_fups = summary["follow_ups"].get("transitioned_to_due", 0)
                ran_auto = summary["automations"].get("executed", 0)
                if claimed or due_fups or ran_auto:
                    self.stdout.write(json.dumps(summary, default=str))
            except Exception as exc:  # pragma: no cover — keep daemon alive across transient DB blips
                self.stderr.write(
                    self.style.ERROR(f"Worker tick error ({type(exc).__name__}); retrying after sleep.")
                )
            finally:
                _safe_close_old_connections()
            for _ in range(poll_seconds):
                if self._stop_requested:
                    break
                time.sleep(1)

        self.stdout.write(self.style.SUCCESS("Automation worker stopped cleanly."))
