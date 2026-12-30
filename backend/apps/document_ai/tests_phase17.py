"""Django REST API test suite for Phase 17 (Resume AI, Document AI, Voice-to-Email).

All Gemini / AIService calls are mocked so zero live external API requests occur.
Execute with: `python manage.py test apps.document_ai.tests_phase17`
"""

from __future__ import annotations

import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ai_engine.services.base_provider import AIGenerationResult, AIUsageMetrics
from apps.ai_engine.services.exceptions import AIQuotaExceededError
from apps.document_ai.models import AIDocument, ResumeDocument

User = get_user_model()


def _mock_ai_result(parsed_json: dict) -> AIGenerationResult:
    return AIGenerationResult(
        text="{}",
        provider="gemini",
        model="gemini-4-hydrogen",
        parsed_json=parsed_json,
        usage=AIUsageMetrics(
            input_tokens=120,
            output_tokens=80,
            total_tokens=200,
        ),
        duration_ms=42,
        metadata={"request_id": "req-test-17"},
    )


class Phase17APITestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.temp_media = tempfile.mkdtemp(prefix="mg_phase17_test_")
        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media,
            VOICE_SERVER_TRANSCRIPTION_ENABLED=False,
        )
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)
        self.addCleanup(lambda: shutil.rmtree(self.temp_media, ignore_errors=True))

        self.user = User.objects.create_user(
            email="owner17@example.com",
            password="StrongPassword!2026",
            is_email_verified=True,
            is_active=True,
        )
        self.other_user = User.objects.create_user(
            email="other17@example.com",
            password="StrongPassword!2026",
            is_email_verified=True,
            is_active=True,
        )

    def _auth(self, user=None):
        self.client.force_authenticate(user=user or self.user)

    def test_unauthenticated_requests_return_401(self):
        for url in (
            "/api/v1/resume/",
            "/api/v1/documents/",
            "/api/v1/voice/languages/",
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_resume_full_lifecycle_and_owner_isolation(self):
        self._auth(self.user)
        sample = SimpleUploadedFile(
            "ananya_resume.txt",
            (
                b"Ananya Reddy\nSenior Backend Engineer\nananya@example.com\n"
                b"Experience: Built Django APIs serving 2M daily requests.\n"
                b"Skills: Python, Django, PostgreSQL, Redis.\n"
            ),
            content_type="text/plain",
        )
        upload_res = self.client.post(
            "/api/v1/resume/upload/",
            {"file": sample, "title": "Ananya Backend CV"},
            format="multipart",
        )
        self.assertEqual(upload_res.status_code, status.HTTP_201_CREATED)
        resume_id = upload_res.data["data"]["resume"]["id"]
        self.assertNotIn("private_storage_path", upload_res.data["data"]["resume"])

        # Cross-user isolation -> 404
        self._auth(self.other_user)
        other_res = self.client.get(f"/api/v1/resume/{resume_id}/")
        self.assertEqual(other_res.status_code, status.HTTP_404_NOT_FOUND)

        self._auth(self.user)
        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result(
                {
                    "personal_info": {"full_name": "Ananya Reddy", "email": "ananya@example.com"},
                    "skills": {"languages": ["Python"]},
                    "uncertain_fields": [],
                }
            ),
        ):
            parse_res = self.client.post(f"/api/v1/resume/{resume_id}/parse/", {}, format="json")
            self.assertEqual(parse_res.status_code, status.HTTP_200_OK)

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result(
                {
                    "quality_score": 86,
                    "ats_estimated_score": 81,
                    "score_breakdown": {"impact": 85},
                    "missing_information": ["GitHub URL"],
                    "weak_sections": [],
                    "recommendations": [],
                }
            ),
        ):
            analyze_res = self.client.post(
                f"/api/v1/resume/{resume_id}/analyze/",
                {"target_role": "Backend Engineer"},
                format="json",
            )
            self.assertEqual(analyze_res.status_code, status.HTTP_200_OK)
            analysis = analyze_res.data["data"]["analysis"]
            self.assertTrue(analysis["is_estimate"])
            self.assertIn("estimate", analysis["ats_disclaimer"].lower())

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result(
                {
                    "match_score": 77,
                    "matched_skills": ["Python", "Django"],
                    "missing_skills": ["Kubernetes"],
                }
            ),
        ):
            match_res = self.client.post(
                f"/api/v1/resume/{resume_id}/match-job/",
                {
                    "job_title": "Staff Engineer",
                    "job_description": "Seeking Python, Django, PostgreSQL, and Kubernetes expertise for cloud APIs.",
                },
                format="json",
            )
            self.assertEqual(match_res.status_code, status.HTTP_200_OK)

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result(
                {
                    "improved_summary": "Backend engineer experienced with high-scale Django systems.",
                    "bullet_improvements": [],
                }
            ),
        ):
            imp_res = self.client.post(
                f"/api/v1/resume/{resume_id}/improve/",
                {"focus_area": "summary"},
                format="json",
            )
            self.assertEqual(imp_res.status_code, status.HTTP_200_OK)

        hist_res = self.client.get(f"/api/v1/resume/{resume_id}/history/")
        self.assertEqual(hist_res.status_code, status.HTTP_200_OK)

        export_res = self.client.get(f"/api/v1/resume/{resume_id}/export/?format=markdown")
        self.assertEqual(export_res.status_code, status.HTTP_200_OK)
        self.assertEqual(export_res.data["data"]["format"], "markdown")

        patch_res = self.client.patch(
            f"/api/v1/resume/{resume_id}/",
            {"title": "Ananya CV v1 Updated"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)

        del_res = self.client.delete(f"/api/v1/resume/{resume_id}/")
        self.assertEqual(del_res.status_code, status.HTTP_200_OK)
        self.assertFalse(ResumeDocument.objects.filter(id=resume_id).exists())

    def test_document_upload_ocr_required_search_summarize_qa_extract_compare(self):
        self._auth(self.user)
        scanned_pdf = SimpleUploadedFile(
            "scanned.pdf",
            (
                b"%PDF-1.4\n"
                b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
                b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
                b"3 0 obj << /Type /Page /Parent 2 0 R >> endobj\n"
                b"4 0 obj << /Type /XObject /Subtype /Image >> stream\n\x00\xff\nendstream endobj\n"
                b"%%EOF\n"
            ),
            content_type="application/pdf",
        )
        ocr_res = self.client.post("/api/v1/documents/upload/", {"file": scanned_pdf}, format="multipart")
        self.assertEqual(ocr_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ocr_res.data["data"]["document"]["processing_status"], "ocr_required")

        doc_a = SimpleUploadedFile(
            "policy_v1.txt",
            b"Refund policy: customers may request a refund within 14 days of purchase.\nSupport: help@example.com\n",
            content_type="text/plain",
        )
        doc_b = SimpleUploadedFile(
            "policy_v2.txt",
            b"Refund policy: customers may request a refund within 30 days of purchase.\nSupport: support@example.com\n",
            content_type="text/plain",
        )
        res_a = self.client.post("/api/v1/documents/upload/", {"file": doc_a, "title": "Policy v1"}, format="multipart")
        res_b = self.client.post("/api/v1/documents/upload/", {"file": doc_b, "title": "Policy v2"}, format="multipart")
        id_a = res_a.data["data"]["document"]["id"]
        id_b = res_b.data["data"]["document"]["id"]

        search_res = self.client.get("/api/v1/documents/search/?q=refund")
        self.assertEqual(search_res.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(search_res.data["data"]["count"], 2)

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result({"summary": "14-day refund window.", "key_points": ["14 days"]}),
        ):
            sum_res = self.client.post(
                f"/api/v1/documents/{id_a}/summarize/",
                {"style": "short"},
                format="json",
            )
            self.assertEqual(sum_res.status_code, status.HTTP_200_OK)

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result(
                {"found_in_document": False, "answer": "Not found in the uploaded document.", "citations": []}
            ),
        ):
            qa_res = self.client.post(
                f"/api/v1/documents/{id_a}/ask/",
                {"question": "What is the CEO salary?"},
                format="json",
            )
            self.assertEqual(qa_res.status_code, status.HTTP_200_OK)
            self.assertFalse(qa_res.data["data"]["interaction"]["result_payload"]["found_in_document"])

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result({"custom_fields": {"Jurisdiction": None}}),
        ):
            ext_res = self.client.post(
                f"/api/v1/documents/{id_a}/extract/",
                {"custom_fields": ["Jurisdiction"]},
                format="json",
            )
            self.assertEqual(ext_res.status_code, status.HTTP_200_OK)

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result({"summary": "Refund window expanded from 14 to 30 days."}),
        ):
            cmp_res = self.client.post(
                "/api/v1/documents/compare/",
                {"document_a_id": id_a, "document_b_id": id_b},
                format="json",
            )
            self.assertEqual(cmp_res.status_code, status.HTTP_200_OK)
            self.assertFalse(cmp_res.data["data"]["comparison"]["is_legal_review"])

        # Cross-user delete blocked
        self._auth(self.other_user)
        self.assertEqual(
            self.client.delete(f"/api/v1/documents/{id_a}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self._auth(self.user)
        self.assertEqual(
            self.client.delete(f"/api/v1/documents/{id_a}/").status_code,
            status.HTTP_200_OK,
        )
        self.assertFalse(AIDocument.objects.filter(id=id_a).exists())

    def test_voice_endpoints_and_quota_handling(self):
        self._auth(self.user)
        lang_res = self.client.get("/api/v1/voice/languages/")
        self.assertEqual(lang_res.status_code, status.HTTP_200_OK)
        self.assertFalse(lang_res.data["data"]["server_transcription"]["enabled"])

        # Fails closed 503 when disabled
        wav = SimpleUploadedFile("clip.wav", b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32, content_type="audio/wav")
        disabled_res = self.client.post("/api/v1/voice/transcribe/", {"audio": wav}, format="multipart")
        self.assertEqual(disabled_res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

        with override_settings(VOICE_SERVER_TRANSCRIPTION_ENABLED=True):
            with patch(
                "apps.ai_engine.services.ai_service.AIService.transcribe_audio",
                return_value=AIGenerationResult(
                    text="Please schedule a meeting on Tuesday morning.",
                    provider="gemini",
                    model="gemini-3.5-transcribe",
                    parsed_json=None,
                    usage=AIUsageMetrics(
                        input_tokens=10,
                        output_tokens=12,
                        total_tokens=22,
                    ),
                    duration_ms=30,
                    metadata={"request_id": "req-voice-1"},
                ),
            ):
                wav2 = SimpleUploadedFile(
                    "clip2.wav",
                    b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32,
                    content_type="audio/wav",
                )
                ok_res = self.client.post(
                    "/api/v1/voice/transcribe/",
                    {"audio": wav2, "language_code": "en-US"},
                    format="multipart",
                )
                self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
                self.assertIn("Tuesday", ok_res.data["data"]["transcript"])

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            return_value=_mock_ai_result(
                {
                    "subject": "Meeting Request — Tuesday Morning",
                    "body_text": "Hello,\n\nCould we schedule a meeting on Tuesday morning?\n\nBest regards,",
                }
            ),
        ):
            gen_res = self.client.post(
                "/api/v1/voice/email/generate/",
                {
                    "transcript": "Please schedule a meeting on Tuesday morning.",
                    "language_code": "en-US",
                    "purpose": "meeting_request",
                    "tone": "professional",
                    "formality": "balanced",
                    "length": "short",
                    "include_subject": True,
                },
                format="json",
            )
            self.assertEqual(gen_res.status_code, status.HTTP_200_OK)
            self.assertFalse(gen_res.data["data"]["draft"]["auto_sent"])

        with patch(
            "apps.ai_engine.services.ai_service.AIService.execute_prompt",
            side_effect=AIQuotaExceededError("Daily AI quota reached."),
        ):
            quota_res = self.client.post(
                "/api/v1/voice/email/generate/",
                {"transcript": "Follow up with the design team about the sprint review."},
                format="json",
            )
            self.assertEqual(quota_res.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
