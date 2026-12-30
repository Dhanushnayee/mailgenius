"""Django + DRF automated test suite for Phase 13:
Email Templates, Email History Management, Draft Versions & Visual Comparison,
and Advanced Server-Side Search & Filtering.
"""

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.services.token_service import issue_tokens_for_user
from apps.emails.constants import DraftSourceType, DraftStatus
from apps.emails.models import EmailDraft, EmailDraftVersion, EmailTemplate

User = get_user_model()


class Phase13EmailManagementAPITests(TestCase):
    """End-to-end API and user-isolation tests for all four Phase 13 modules."""

    def setUp(self):
        cache.clear()
        now = timezone.now()
        self.user_a = User.objects.create_user(
            email="phase13_alice@example.com",
            password="StrongPassword!123",
            first_name="Alice",
            last_name="Morgan",
            is_active=True,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
        )
        self.user_b = User.objects.create_user(
            email="phase13_bob@example.com",
            password="StrongPassword!456",
            first_name="Bob",
            last_name="Chen",
            is_active=True,
            is_email_verified=True,
            email_verified_at=now,
            terms_accepted_at=now,
        )

    def _auth_client(self, user):
        client = APIClient()
        tokens = issue_tokens_for_user(user, remember_me=False)
        client.cookies["mg_access_token"] = tokens["access_token"]
        return client

    def test_template_crud_duplicate_favorite_archive_preview_and_isolation(self):
        client_a = self._auth_client(self.user_a)
        client_b = self._auth_client(self.user_b)

        # Unauthenticated blocked
        self.assertEqual(
            APIClient().get("/api/v1/templates/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Categories endpoint returns 6 groups (5 domain groups + custom)
        cat_res = client_a.get("/api/v1/templates/categories/")
        self.assertEqual(cat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cat_res.data["data"]["groups"]), 6)

        # Create template with dynamic variables and XSS attempt
        create_res = client_a.post(
            "/api/v1/templates/",
            {
                "name": "Client Proposal Follow-up",
                "description": "Follow up after sending a proposal",
                "category": "business_proposal",
                "subject": "Following up on {{project_name}} for {{company_name}}",
                "body_html": (
                    "<p>Hi {{recipient_name}},</p>"
                    "<p>Checking in on {{project_name}}.</p>"
                    "<script>alert(1)</script>"
                ),
                "tags": ["sales", "proposal", "Sales"],
                "variables": [
                    {"variable_name": "recipient_name", "required": True},
                    {"variable_name": "project_name", "required": True},
                    {"variable_name": "company_name", "required": False, "default_value": "Acme"},
                ],
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        tpl = create_res.data["data"]["template"]
        tpl_id = tpl["id"]
        self.assertEqual(tpl["category_group"], "professional")
        self.assertEqual(tpl["tags"], ["sales", "proposal"])
        self.assertNotIn("<script", tpl["body_html"].lower())
        self.assertEqual(len(tpl["variables"]), 3)

        # Strict preview blocks when required variable is missing
        missing_res = client_a.post(
            f"/api/v1/templates/{tpl_id}/preview/",
            {"variables": {"recipient_name": "Jordan"}, "strict_required": True},
            format="json",
        )
        self.assertEqual(missing_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("project_name", missing_res.data["errors"]["missing_required"])

        # Preview escapes HTML in variable values and records usage when requested
        preview_res = client_a.post(
            f"/api/v1/templates/{tpl_id}/preview/",
            {
                "variables": {
                    "recipient_name": "<img src=x onerror=alert(1)>Jordan",
                    "project_name": "Cloud Migration",
                },
                "strict_required": True,
                "record_usage": True,
            },
            format="json",
        )
        self.assertEqual(preview_res.status_code, status.HTTP_200_OK)
        preview = preview_res.data["data"]["preview"]
        self.assertEqual(preview["rendered_subject"], "Following up on Cloud Migration for Acme")
        self.assertNotIn("<img", preview["rendered_body_html"].lower())
        self.assertIn("&lt;img", preview["rendered_body_html"].lower())
        self.assertEqual(EmailTemplate.objects.get(id=tpl_id).usage_count, 1)

        # Favorite, archive, duplicate
        fav_res = client_a.post(f"/api/v1/templates/{tpl_id}/favorite/", format="json")
        self.assertTrue(fav_res.data["data"]["template"]["is_favorite"])

        dup_res = client_a.post(f"/api/v1/templates/{tpl_id}/duplicate/", format="json")
        self.assertEqual(dup_res.status_code, status.HTTP_201_CREATED)
        self.assertIn("(Copy)", dup_res.data["data"]["template"]["name"])

        arch_res = client_a.post(f"/api/v1/templates/{tpl_id}/archive/", format="json")
        self.assertTrue(arch_res.data["data"]["template"]["is_archived"])

        # Cross-user isolation: User B gets 404 on every template action
        self.assertEqual(
            client_b.get(f"/api/v1/templates/{tpl_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            client_b.patch(
                f"/api/v1/templates/{tpl_id}/", {"name": "Hacked"}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            client_b.delete(f"/api/v1/templates/{tpl_id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_email_history_filters_archive_trash_restore_and_duplicate(self):
        client_a = self._auth_client(self.user_a)
        client_b = self._auth_client(self.user_b)

        draft = EmailDraft.objects.create(
            user=self.user_a,
            from_email=self.user_a.email,
            to_recipients=["client@example.com"],
            subject="AI Launch Announcement",
            body_html="<p>We are launching next quarter.</p>",
            body_text="We are launching next quarter.",
            source_type=DraftSourceType.AI_GENERATED,
            ai_operation="email_generation",
            word_count=5,
            character_count=31,
        )

        # List AI-generated history
        list_res = client_a.get("/api/v1/email/history/?view=ai_generated")
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data["data"]["items"]), 1)

        # Archive -> appears in archived view
        arch_res = client_a.post(f"/api/v1/email/history/{draft.id}/archive/", format="json")
        self.assertEqual(arch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(arch_res.data["data"]["item"]["status"], DraftStatus.ARCHIVED)

        # Restore from archive
        res_restore = client_a.post(f"/api/v1/email/history/{draft.id}/restore/", format="json")
        self.assertEqual(res_restore.status_code, status.HTTP_200_OK)
        self.assertEqual(res_restore.data["data"]["item"]["status"], DraftStatus.DRAFT)

        # Soft-delete to Trash -> Restore -> Permanent delete
        trash_res = client_a.delete(f"/api/v1/email/history/{draft.id}/")
        self.assertEqual(trash_res.status_code, status.HTTP_200_OK)
        self.assertFalse(trash_res.data["data"]["permanent"])
        self.assertEqual(
            len(client_a.get("/api/v1/email/history/?view=trash").data["data"]["items"]),
            1,
        )

        # Cross-user blocked
        self.assertEqual(
            client_b.get(f"/api/v1/email/history/{draft.id}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Duplicate creates a new editable draft
        dup_res = client_a.post(f"/api/v1/email/history/{draft.id}/duplicate/", format="json")
        self.assertEqual(dup_res.status_code, status.HTTP_201_CREATED)
        self.assertIn("(Copy)", dup_res.data["data"]["draft"]["subject"])

        # Permanent delete removes record
        perm_res = client_a.delete(f"/api/v1/email/history/{draft.id}/?permanent=true")
        self.assertEqual(perm_res.status_code, status.HTTP_200_OK)
        self.assertFalse(EmailDraft.objects.filter(id=draft.id).exists())

    def test_draft_versions_checkpoints_compare_restore_and_isolation(self):
        client_a = self._auth_client(self.user_a)
        client_b = self._auth_client(self.user_b)

        # Creating a non-empty draft via API creates initial v1 snapshot
        create_res = client_a.post(
            "/api/v1/emails/drafts/",
            {
                "to_recipients": ["director@example.com"],
                "subject": "Budget Draft v1",
                "body_html": "<p>Initial budget outline for Q4.</p>",
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        draft_id = create_res.data["data"]["draft"]["id"]

        v_list_1 = client_a.get(f"/api/v1/email/drafts/{draft_id}/versions/")
        self.assertEqual(v_list_1.status_code, status.HTTP_200_OK)
        self.assertEqual(len(v_list_1.data["data"]["items"]), 1)
        v1_id = v_list_1.data["data"]["items"][0]["id"]

        # Ordinary small autosave does NOT spam a second version
        client_a.patch(
            f"/api/v1/emails/drafts/{draft_id}/",
            {"body_html": "<p>Initial budget outline for Q4!</p>"},
            format="json",
        )
        self.assertEqual(EmailDraftVersion.objects.filter(draft_id=draft_id).count(), 1)

        # Update draft meaningfully and save manual checkpoint v2
        client_a.patch(
            f"/api/v1/emails/drafts/{draft_id}/",
            {
                "subject": "Budget Draft v2 Executive",
                "body_html": "<p>Updated executive Q4 budget with vendor breakdown.</p>",
            },
            format="json",
        )
        cp_res = client_a.post(
            f"/api/v1/email/drafts/{draft_id}/versions/",
            {"change_description": "Before board review"},
            format="json",
        )
        self.assertEqual(cp_res.status_code, status.HTTP_201_CREATED)
        v2_id = cp_res.data["data"]["version"]["id"]
        self.assertEqual(cp_res.data["data"]["version"]["version_number"], 2)

        # Compare v1 vs v2
        cmp_res = client_a.get(
            f"/api/v1/email/drafts/{draft_id}/versions/compare/?from_version_id={v1_id}&to_version_id={v2_id}"
        )
        self.assertEqual(cmp_res.status_code, status.HTTP_200_OK)
        self.assertTrue(cmp_res.data["data"]["comparison"]["has_changes"])
        self.assertTrue(cmp_res.data["data"]["comparison"]["subject_changed"])

        # Restore v1 -> non-destructively creates v3 while preserving recipients & draft ID
        restore_res = client_a.post(
            f"/api/v1/email/drafts/{draft_id}/versions/{v1_id}/restore/",
            format="json",
        )
        self.assertEqual(restore_res.status_code, status.HTTP_200_OK)
        self.assertEqual(restore_res.data["data"]["draft"]["subject"], "Budget Draft v1")
        self.assertEqual(
            restore_res.data["data"]["draft"]["to_recipients"], ["director@example.com"]
        )
        self.assertEqual(restore_res.data["data"]["version"]["version_number"], 3)

        # Deleting latest version is blocked; deleting v1 succeeds
        latest_id = restore_res.data["data"]["version"]["id"]
        self.assertEqual(
            client_a.delete(f"/api/v1/email/drafts/{draft_id}/versions/{latest_id}/").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            client_a.delete(f"/api/v1/email/drafts/{draft_id}/versions/{v1_id}/").status_code,
            status.HTTP_200_OK,
        )

        # Cross-user isolation
        self.assertEqual(
            client_b.get(f"/api/v1/email/drafts/{draft_id}/versions/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_advanced_search_multi_word_filters_pagination_and_isolation(self):
        client_a = self._auth_client(self.user_a)
        client_b = self._auth_client(self.user_b)

        EmailDraft.objects.create(
            user=self.user_a,
            from_email=self.user_a.email,
            to_recipients=["vp-engineering@acme.io"],
            subject="Quarterly Roadmap Alignment",
            body_html="<p>Sharing the Q4 architecture milestones.</p>",
            body_text="Sharing the Q4 architecture milestones.",
            is_starred=True,
            source_type=DraftSourceType.AI_GENERATED,
        )
        EmailDraft.objects.create(
            user=self.user_b,
            from_email=self.user_b.email,
            to_recipients=["vp-engineering@acme.io"],
            subject="Quarterly Roadmap Alignment Secret",
            body_html="<p>User B confidential roadmap.</p>",
            body_text="User B confidential roadmap.",
        )
        EmailTemplate.objects.create(
            user=self.user_a,
            name="Roadmap Update Template",
            category="project_update",
            category_group="professional",
            subject="Monthly Roadmap",
            body_html="<p>Milestones for {{project_name}}</p>",
            body_text="Milestones for {{project_name}}",
            tags=["roadmap", "executive"],
        )

        # Multi-word case-insensitive search across both drafts and templates (strictly user A)
        res_all = client_a.get("/api/v1/email/search/?q=ROADMAP+milestones&scope=all")
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        self.assertEqual(res_all.data["data"]["counts"]["total"], 2)
        self.assertEqual(res_all.data["data"]["counts"]["drafts"], 1)
        self.assertEqual(res_all.data["data"]["counts"]["templates"], 1)

        # Filter by recipient + favorite + ai_generated
        res_filtered = client_a.get(
            "/api/v1/email/search/?recipient=vp-engineering@acme.io&is_favorite=true&ai_generated=true"
        )
        self.assertEqual(res_filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_filtered.data["data"]["items"]), 1)
        self.assertEqual(res_filtered.data["data"]["items"][0]["subject"], "Quarterly Roadmap Alignment")

        # User B never sees User A's records in search or suggestions
        res_b = client_b.get("/api/v1/email/search/?q=Roadmap")
        self.assertEqual(res_b.data["data"]["counts"]["total"], 1)
        self.assertEqual(
            res_b.data["data"]["items"][0]["subject"], "Quarterly Roadmap Alignment Secret"
        )

        sug_res = client_a.get("/api/v1/email/search/suggestions/?q=road")
        self.assertEqual(sug_res.status_code, status.HTTP_200_OK)
        self.assertTrue(len(sug_res.data["data"]["suggestions"]) >= 1)
