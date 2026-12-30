"""Pure-Python stdlib unit tests for Phase 18 timezone/DST validation & rule engine.

Runs directly with `PYTHONPATH=backend python3 -m unittest apps.automation.tests_pure_phase18`
without requiring Django ORM, PostgreSQL, or external network access.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timezone as dt_timezone

from apps.automation.constants import (
    AUTOMATION_STARTER_TEMPLATES,
    AUTOMATION_TRIGGER_CAPABILITIES,
    HONEST_SCHEDULED_STATUS_LABELS,
    ErrorCategory,
    FollowUpStatus,
    ScheduledEmailStatus,
)
from apps.automation.datetime_utils import (
    classify_followup_bucket,
    format_utc_in_timezone,
    format_utc_offset,
    parse_and_validate_local_schedule,
    parse_local_datetime_strict,
    validate_iana_timezone,
)
from apps.automation.exceptions import (
    DSTAmbiguousTimeError,
    DSTNonexistentTimeError,
    RuleValidationError,
    ScheduleValidationError,
    TimezoneValidationError,
)
from apps.automation.rule_engine import (
    build_scheduled_idempotency_key,
    classify_send_error,
    compute_send_approval_hash,
    evaluate_conditions,
    normalize_email_list,
    normalize_followup_ai_response,
    sanitize_diagnostic_message,
    text_to_safe_html,
    validate_automation_rule,
)

UTC = dt_timezone.utc


class Phase18TimezoneAndDSTTests(unittest.TestCase):
    """Strict IANA timezone, future bounds, and DST gap/fold detection tests."""

    def test_validate_iana_timezone_accepts_standard_zones(self):
        for tz_name in ("UTC", "Asia/Kolkata", "America/New_York", "Europe/London"):
            cleaned, zone = validate_iana_timezone(f"  {tz_name} ")
            self.assertEqual(cleaned, tz_name)
            self.assertIsNotNone(zone)

    def test_validate_iana_timezone_rejects_invalid_and_traversal_inputs(self):
        for bad in ("", "   ", None, "Mars/Olympus_Mons", "../etc/passwd", "UTC\r\nEvil", "A" * 65):
            with self.assertRaises(TimezoneValidationError):
                validate_iana_timezone(bad)

    def test_asia_kolkata_converts_accurately_to_utc(self):
        now = datetime(2026, 6, 1, 8, 0, 0, tzinfo=UTC)
        resolved = parse_and_validate_local_schedule(
            local_date="2026-06-01",
            local_time="15:30",
            timezone_name="Asia/Kolkata",
            now_utc=now,
        )
        # 15:30 IST (UTC+05:30) == 10:00 UTC
        self.assertEqual(resolved.utc_datetime, datetime(2026, 6, 1, 10, 0, 0, tzinfo=UTC))
        self.assertEqual(resolved.utc_offset_label, "UTC+05:30")
        self.assertEqual(resolved.timezone_name, "Asia/Kolkata")
        self.assertEqual(resolved.dst_fold, 0)

    def test_rejects_past_too_soon_and_too_far_schedules(self):
        now = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)

        with self.assertRaises(ScheduleValidationError) as past_ctx:
            parse_and_validate_local_schedule(
                local_date="2026-06-01",
                local_time="11:59",
                timezone_name="UTC",
                now_utc=now,
            )
        self.assertEqual(past_ctx.exception.code, "schedule_in_past")

        with self.assertRaises(ScheduleValidationError) as soon_ctx:
            parse_and_validate_local_schedule(
                local_date="2026-06-01",
                local_time="12:00:30",
                timezone_name="UTC",
                now_utc=now,
                min_lead_seconds=60,
            )
        self.assertEqual(soon_ctx.exception.code, "schedule_too_soon")

        with self.assertRaises(ScheduleValidationError) as far_ctx:
            parse_and_validate_local_schedule(
                local_date="2028-01-01",
                local_time="12:00",
                timezone_name="UTC",
                now_utc=now,
                max_horizon_days=365,
            )
        self.assertEqual(far_ctx.exception.code, "schedule_too_far")

    def test_dst_spring_forward_nonexistent_time_rejected_with_suggestion(self):
        # America/New_York springs forward on Sunday 2026-03-08 at 02:00 -> 03:00
        with self.assertRaises(DSTNonexistentTimeError) as ctx:
            parse_local_datetime_strict("2026-03-08", "02:30", "America/New_York")
        self.assertEqual(ctx.exception.code, "dst_nonexistent_time")
        self.assertIn("suggested_after_gap", ctx.exception.extra)
        self.assertTrue(ctx.exception.extra["suggested_after_gap"].startswith("2026-03-08 03:"))

    def test_dst_fall_back_ambiguous_time_requires_and_respects_dst_fold(self):
        # America/New_York falls back on Sunday 2026-11-01 at 02:00 -> 01:00
        with self.assertRaises(DSTAmbiguousTimeError) as ctx:
            parse_local_datetime_strict("2026-11-01", "01:30", "America/New_York")
        self.assertEqual(ctx.exception.code, "dst_ambiguous_time")
        candidates = ctx.exception.extra.get("candidates")
        self.assertEqual(len(candidates), 2)
        self.assertEqual([c["dst_fold"] for c in candidates], [0, 1])

        first = parse_local_datetime_strict("2026-11-01", "01:30", "America/New_York", dst_fold=0)
        second = parse_local_datetime_strict("2026-11-01", "01:30", "America/New_York", dst_fold=1)
        self.assertEqual(first.utc_datetime, datetime(2026, 11, 1, 5, 30, 0, tzinfo=UTC))
        self.assertEqual(second.utc_datetime, datetime(2026, 11, 1, 6, 30, 0, tzinfo=UTC))
        self.assertEqual((second.utc_datetime - first.utc_datetime).total_seconds(), 3600)

    def test_naive_iso_string_also_undergoes_dst_gap_validation(self):
        now = datetime(2026, 3, 1, 0, 0, 0, tzinfo=UTC)
        with self.assertRaises(DSTNonexistentTimeError):
            parse_and_validate_local_schedule(
                scheduled_for="2026-03-08T02:30:00",
                timezone_name="America/New_York",
                now_utc=now,
            )

    def test_format_utc_in_timezone_and_offset_helper(self):
        self.assertEqual(format_utc_offset(None), "UTC+00:00")
        info = format_utc_in_timezone(datetime(2026, 6, 1, 10, 0, tzinfo=UTC), "Asia/Kolkata")
        self.assertEqual(info["local_date"], "2026-06-01")
        self.assertEqual(info["local_time"], "15:30")
        self.assertEqual(info["utc_offset_label"], "UTC+05:30")

    def test_classify_followup_bucket(self):
        now = datetime(2026, 6, 10, 12, 0, 0, tzinfo=UTC)
        self.assertEqual(
            classify_followup_bucket(now, FollowUpStatus.COMPLETED.value, "UTC", now_utc=now),
            "completed",
        )
        self.assertEqual(
            classify_followup_bucket(now, FollowUpStatus.CANCELLED.value, "UTC", now_utc=now),
            "cancelled",
        )
        self.assertEqual(
            classify_followup_bucket(
                datetime(2026, 6, 10, 15, 0, tzinfo=UTC),
                FollowUpStatus.SNOOZED.value,
                "UTC",
                now_utc=now,
            ),
            "snoozed",
        )
        self.assertEqual(
            classify_followup_bucket(
                datetime(2026, 6, 10, 11, 0, tzinfo=UTC),
                FollowUpStatus.PENDING.value,
                "UTC",
                now_utc=now,
            ),
            "overdue",
        )
        self.assertEqual(
            classify_followup_bucket(
                datetime(2026, 6, 10, 18, 0, tzinfo=UTC),
                FollowUpStatus.PENDING.value,
                "UTC",
                now_utc=now,
            ),
            "today",
        )
        self.assertEqual(
            classify_followup_bucket(
                datetime(2026, 6, 12, 9, 0, tzinfo=UTC),
                FollowUpStatus.PENDING.value,
                "UTC",
                now_utc=now,
            ),
            "upcoming",
        )


class Phase18AutomationRuleEngineTests(unittest.TestCase):
    """Allowlisted schema validation, conditions, send-approval hash, and safety helpers."""

    def test_starter_templates_never_silently_enable_auto_send(self):
        self.assertEqual(len(AUTOMATION_STARTER_TEMPLATES), 6)
        for tpl in AUTOMATION_STARTER_TEMPLATES:
            self.assertFalse(tpl["explicit_send_authorized"], f"{tpl['key']} must not auto-authorize")
            validated = validate_automation_rule(
                trigger_type=tpl["trigger_type"],
                trigger_config=tpl["trigger_config"],
                conditions=tpl["conditions"],
                condition_logic=tpl["condition_logic"],
                action_type=tpl["action_type"],
                action_config=tpl["action_config"],
                timezone_name="UTC",
            )
            self.assertEqual(validated["trigger_type"], tpl["trigger_type"])

    def test_gmail_realtime_push_marked_unavailable_and_rejected(self):
        push_caps = [c for c in AUTOMATION_TRIGGER_CAPABILITIES if c["type"] == "gmail_realtime_push"]
        self.assertEqual(len(push_caps), 1)
        self.assertFalse(push_caps[0]["available"])

        with self.assertRaises(RuleValidationError) as ctx:
            validate_automation_rule(
                trigger_type="gmail_realtime_push",
                trigger_config={},
                conditions=[],
                condition_logic="AND",
                action_type="send_in_app_notification",
                action_config={"title": "Hi", "message": "Body"},
                timezone_name="UTC",
            )
        self.assertEqual(ctx.exception.code, "unsupported_trigger")

    def test_rejects_arbitrary_code_keys_and_external_notification_urls(self):
        for bad_key in ("code", "eval", "sql", "shell", "__proto__"):
            with self.assertRaises(RuleValidationError) as ctx:
                validate_automation_rule(
                    trigger_type="manual_run",
                    trigger_config={bad_key: "1+1"},
                    conditions=[],
                    condition_logic="AND",
                    action_type="send_in_app_notification",
                    action_config={"title": "Hi", "message": "Body"},
                    timezone_name="UTC",
                )
            self.assertEqual(ctx.exception.code, "forbidden_rule_key")

        with self.assertRaises(RuleValidationError):
            validate_automation_rule(
                trigger_type="manual_run",
                trigger_config={},
                conditions=[],
                condition_logic="AND",
                action_type="send_in_app_notification",
                action_config={
                    "title": "Hi",
                    "message": "Body",
                    "action_url": "https://evil.example/phish",
                },
                timezone_name="UTC",
            )

    def test_evaluate_conditions_and_or_negate(self):
        ctx = {
            "subject": "Q3 Proposal Follow-up",
            "recipients": ["client@example.com"],
            "followup_status": "due",
            "scheduled_email_status": "sent",
            "priority": "high",
        }
        conds = [
            {"field": "subject_contains", "value": "proposal", "negate": False},
            {"field": "priority_in", "value": ["urgent"], "negate": False},
        ]
        self.assertFalse(evaluate_conditions(conds, "AND", ctx))
        self.assertTrue(evaluate_conditions(conds, "OR", ctx))

        negated = [{"field": "priority_in", "value": ["urgent"], "negate": True}]
        self.assertTrue(evaluate_conditions(negated, "AND", ctx))

        # Monday 2026-06-08 10:00 UTC
        monday_10 = datetime(2026, 6, 8, 10, 0, tzinfo=UTC)
        sched_cond = [
            {
                "field": "schedule_matches",
                "value": {"weekdays": [0, 1, 2, 3, 4], "start_hour": 9, "end_hour": 17},
                "negate": False,
            }
        ]
        self.assertTrue(
            evaluate_conditions(sched_cond, "AND", {}, timezone_name="UTC", now_utc=monday_10)
        )
        saturday_10 = datetime(2026, 6, 13, 10, 0, tzinfo=UTC)
        self.assertFalse(
            evaluate_conditions(sched_cond, "AND", {}, timezone_name="UTC", now_utc=saturday_10)
        )

    def test_send_approval_hash_changes_on_every_material_mutation(self):
        base = {
            "sender_connection_id": "conn-1",
            "to_emails": ["a@example.com", "b@example.com"],
            "cc_emails": [],
            "bcc_emails": [],
            "subject": "Weekly update",
            "body_html": "<p>Hello</p>",
            "body_text": "Hello",
            "trigger_type": "manual_run",
            "trigger_config": {},
            "conditions": [],
            "condition_logic": "AND",
            "delay_minutes": 15,
        }
        base_hash = compute_send_approval_hash(**base)
        # Order/case insensitive recipient normalization preserves hash
        reordered = {**base, "to_emails": ["B@example.com", "a@example.com"]}
        self.assertEqual(base_hash, compute_send_approval_hash(**reordered))

        mutations = [
            {"sender_connection_id": "conn-2"},
            {"to_emails": ["a@example.com", "c@example.com"]},
            {"cc_emails": ["cc@example.com"]},
            {"bcc_emails": ["bcc@example.com"]},
            {"subject": "Weekly update (edited)"},
            {"body_text": "Hello edited"},
            {"trigger_type": "followup_due"},
            {"conditions": [{"field": "subject_contains", "value": "invoice", "negate": False}]},
            {"delay_minutes": 30},
        ]
        for patch in mutations:
            mutated_hash = compute_send_approval_hash(**{**base, **patch})
            self.assertNotEqual(base_hash, mutated_hash, f"Hash did not change for {patch}")

    def test_classify_send_error_categories(self):
        self.assertEqual(
            classify_send_error("gmail_send_outcome_uncertain", 504),
            ErrorCategory.AMBIGUOUS_UNKNOWN.value,
        )
        self.assertEqual(
            classify_send_error("read_timeout"),
            ErrorCategory.AMBIGUOUS_UNKNOWN.value,
        )
        self.assertEqual(
            classify_send_error("gmail_send_scope_required", 403),
            ErrorCategory.REAUTHORIZATION_REQUIRED.value,
        )
        self.assertEqual(
            classify_send_error("gmail_reauthorization_required", 401),
            ErrorCategory.REAUTHORIZATION_REQUIRED.value,
        )
        self.assertEqual(
            classify_send_error("gmail_rate_limited", 429),
            ErrorCategory.TRANSIENT_RETRYABLE.value,
        )
        self.assertEqual(
            classify_send_error("gmail_provider_unavailable", 502),
            ErrorCategory.TRANSIENT_RETRYABLE.value,
        )
        self.assertEqual(
            classify_send_error("gmail_send_validation_error", 400),
            ErrorCategory.PERMANENT_FAILURE.value,
        )

    def test_idempotency_key_is_stable_and_honest_status_label_present(self):
        uid = "123e4567-e89b-12d3-a456-426614174000"
        self.assertEqual(
            build_scheduled_idempotency_key(uid),
            "sched-123e4567e89b12d3a456426614174000",
        )
        self.assertEqual(
            HONEST_SCHEDULED_STATUS_LABELS[ScheduledEmailStatus.SENT.value],
            "Accepted by Gmail",
        )

    def test_normalize_email_list_deduplicates_and_rejects_crlf(self):
        self.assertEqual(
            normalize_email_list(["Alice@Example.com", "alice@example.com"], field_name="to_emails"),
            ["alice@example.com"],
        )
        with self.assertRaises(RuleValidationError):
            normalize_email_list(["bad@example.com\r\nBcc:evil@example.com"], field_name="to_emails")

    def test_normalize_followup_ai_response_escapes_html_and_never_auto_sends(self):
        raw = {
            "variations": [
                {
                    "subject": "Subject: Checking in on proposal",
                    "body_text": "Subject: stray\nHi <script>alert(1)</script>,\n\nJust checking in.",
                    "objective_fit": "Polite check-in",
                    "missing_context_notes": ["Confirm whether pricing sheet was attached."],
                }
            ]
        }
        result = normalize_followup_ai_response(
            raw,
            original_subject="Q3 Proposal",
            objective="proposal_followup",
        )
        self.assertFalse(result["auto_sent"])
        var = result["variations"][0]
        self.assertFalse(var["auto_sent"])
        self.assertEqual(var["subject"], "Checking in on proposal")
        self.assertNotIn("<script>", var["body_html"])
        self.assertIn("&lt;script&gt;", var["body_html"])
        self.assertEqual(len(var["missing_context_notes"]), 1)

    def test_text_to_safe_html_and_sanitize_diagnostic_message(self):
        self.assertEqual(text_to_safe_html("A & B\nC"), "<p>A &amp; B<br>C</p>")
        raw = (
            "Failed auth Bearer eyJhbGciOi.secret.token key=AIzaSyDummySecretValue123456 "
            "for alice@example.com at /var/app/private/file.txt\nSecond traceback line"
        )
        safe = sanitize_diagnostic_message(raw)
        self.assertNotIn("eyJhbGciOi", safe)
        self.assertNotIn("AIzaSyDummySecretValue123456", safe)
        self.assertNotIn("alice@example.com", safe)
        self.assertNotIn("/var/app/private/file.txt", safe)
        self.assertNotIn("Second traceback line", safe)


if __name__ == "__main__":
    unittest.main()
