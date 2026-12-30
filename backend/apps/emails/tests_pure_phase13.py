"""Pure-Python stdlib unit tests for Phase 13 Email Templates, Versions, and Search helpers.

Executable directly without Django/PostgreSQL via:
    PYTHONPATH=backend python3 -m unittest backend/apps/emails/tests_pure_phase13.py
"""

import unittest

from apps.emails.services.phase13_helpers import (
    TEMPLATE_CATEGORY_GROUPS,
    TEMPLATE_CATEGORY_LOOKUP,
    compute_relevance_score,
    compute_version_diff,
    extract_template_variables,
    get_category_group,
    get_category_info,
    is_valid_variable_name,
    normalize_tags,
    normalize_template_variables_meta,
    render_template_with_variables,
    should_auto_snapshot,
    tokenize_search_query,
)


class Phase13PureHelpersTests(unittest.TestCase):
    def test_category_taxonomy_completeness(self):
        """All 5 required groups + custom (29 categories total) are registered cleanly."""
        group_ids = [g["id"] for g in TEMPLATE_CATEGORY_GROUPS]
        self.assertEqual(
            group_ids,
            ["professional", "academic", "career", "personal", "customer", "custom"],
        )
        self.assertEqual(len(TEMPLATE_CATEGORY_LOOKUP), 29)
        self.assertEqual(get_category_group("job_application"), "career")
        self.assertEqual(get_category_group("professor_communication"), "academic")
        self.assertEqual(get_category_group("complaint_response"), "customer")
        self.assertIsNone(get_category_info("nonexistent_category"))

    def test_extract_template_variables_safe_and_ordered(self):
        subject = "Hello {{recipient_name}} regarding {{ project_name }}"
        body = (
            "<p>Hi {{recipient_name}},</p>"
            "<p>Please review {{project_name}} before {{deadline}}.</p>"
            "<p>Ignore unsafe {{__import__('os')}} or {{a.b}} expressions.</p>"
        )
        found = extract_template_variables(subject, body)
        self.assertEqual(found, ["recipient_name", "project_name", "deadline"])
        self.assertFalse(is_valid_variable_name("__import__('os')"))
        self.assertFalse(is_valid_variable_name("123bad"))
        self.assertTrue(is_valid_variable_name("custom_field_2"))

    def test_render_template_escapes_html_and_prevents_recursive_injection(self):
        subject = "Proposal for {{company_name}}"
        body = "<p>Hi {{recipient_name}}, welcome to {{company_name}}.</p>"
        meta = [
            {"variable_name": "recipient_name", "required": True},
            {"variable_name": "company_name", "required": True},
        ]
        # Malicious XSS payload & nested placeholder attempt in values
        rendered = render_template_with_variables(
            subject,
            body,
            meta,
            {
                "recipient_name": "<script>alert('xss')</script>Alice",
                "company_name": "{{recipient_name}} & <b>Acme</b>\r\nBcc: evil@attacker.com",
            },
            strict_required=True,
        )
        self.assertTrue(rendered["is_valid"])
        self.assertEqual(rendered["missing_required"], [])
        # Script tag must be escaped/neutralized, never executable HTML
        self.assertNotIn("<script>", rendered["rendered_body_html"].lower())
        self.assertIn("&lt;script&gt;", rendered["rendered_body_html"])
        # Subject must strip CR/LF header injection
        self.assertNotIn("\r", rendered["rendered_subject"])
        self.assertNotIn("\n", rendered["rendered_subject"])
        # Single-pass substitution must not recursively expand {{recipient_name}} inside company_name
        self.assertIn("{{recipient_name}}", rendered["rendered_subject"])

    def test_render_template_validates_missing_required_variables(self):
        subject = "Hi {{recipient_name}}"
        body = "<p>Meeting on {{meeting_time}} with {{sender_name}}.</p>"
        meta = [
            {"variable_name": "recipient_name", "required": True},
            {"variable_name": "sender_name", "required": True},
            {"variable_name": "meeting_time", "required": False},
        ]
        rendered = render_template_with_variables(
            subject,
            body,
            meta,
            {"recipient_name": "Jordan"},
            strict_required=True,
        )
        self.assertFalse(rendered["is_valid"])
        self.assertEqual(rendered["missing_required"], ["sender_name"])
        self.assertEqual(rendered["unresolved_optional"], ["meeting_time"])

    def test_normalize_variables_strips_secret_defaults(self):
        meta = normalize_template_variables_meta(
            "Reset {{api_key}}",
            "<p>Use {{custom_note}}</p>",
            [
                {
                    "variable_name": "api_key",
                    "required": True,
                    "default_value": "sk-secret-value",
                },
                {
                    "variable_name": "custom_note",
                    "required": False,
                    "default_value": "Q4 Review",
                },
            ],
        )
        by_name = {m["variable_name"]: m for m in meta}
        self.assertEqual(by_name["api_key"]["default_value"], "")
        self.assertEqual(by_name["custom_note"]["default_value"], "Q4 Review")

    def test_normalize_tags_deduplicates_and_bounds(self):
        tags = normalize_tags(["Sales", " sales ", "Q4  Update", "", "Follow-up"])
        self.assertEqual(tags, ["Sales", "Q4 Update", "Follow-up"])

    def test_should_auto_snapshot_prevents_keystroke_spam(self):
        # Small keystroke edit 5 seconds after last snapshot should NOT trigger a version
        self.assertFalse(
            should_auto_snapshot(
                "Weekly Update",
                "Hello team, here is the status.",
                "Weekly Update",
                "Hello team, here is the status!",
                seconds_since_last_version=5,
            )
        )
        # Blank draft transitioning to first words should NOT snapshot blank state
        self.assertFalse(
            should_auto_snapshot("", "", "Draft", "Starting text", seconds_since_last_version=None)
        )
        # Large meaningful rewrite after 90s SHOULD snapshot
        long_old = "This is the original email paragraph discussing timeline milestones."
        long_new = long_old + " " + ("Additional detailed executive deliverables and dates. " * 4)
        self.assertTrue(
            should_auto_snapshot(
                "Weekly Update",
                long_old,
                "Weekly Update",
                long_new,
                seconds_since_last_version=90,
            )
        )
        # Subject change after 10 minute cooldown SHOULD snapshot
        self.assertTrue(
            should_auto_snapshot(
                "Old Subject",
                "Same body text.",
                "New Subject",
                "Same body text.",
                seconds_since_last_version=600,
            )
        )

    def test_compute_version_diff_real_line_and_word_deltas(self):
        diff = compute_version_diff(
            "Q3 Roadmap",
            "Hello team,\nWe launch on Monday.\nRegards,\nAlex",
            "Q4 Roadmap Final",
            "Hello team,\nWe launch on Tuesday with updated QA.\nThanks,\nAlex\nPS: Slides attached.",
        )
        self.assertTrue(diff["has_changes"])
        self.assertTrue(diff["subject_changed"])
        self.assertGreater(diff["summary"]["modified_lines"], 0)
        self.assertGreater(diff["summary"]["added_lines"], 0)
        self.assertGreater(diff["summary"]["word_delta"], 0)
        self.assertGreater(diff["summary"]["character_delta"], 0)

        # Identical snapshots report zero changes
        same = compute_version_diff("Same", "Line 1\nLine 2", "Same", "Line 1\nLine 2")
        self.assertFalse(same["has_changes"])
        self.assertEqual(same["summary"]["word_delta"], 0)

    def test_search_tokenizer_and_relevance_scoring(self):
        terms = tokenize_search_query('  "Q4 Roadmap"  Client@Example.com  roadmap  ')
        self.assertEqual(terms, ["q4 roadmap", "client@example.com", "roadmap"])
        score_high = compute_relevance_score(
            ["roadmap"], primary_text="Roadmap review", secondary_text="", metadata_text=""
        )
        score_low = compute_relevance_score(
            ["roadmap"], primary_text="Weekly notes", secondary_text="Mentioned roadmap briefly"
        )
        self.assertGreater(score_high, score_low)


if __name__ == "__main__":
    unittest.main()
