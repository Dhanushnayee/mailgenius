"""Comprehensive automated tests for Phase 06:
User Profiles, Private Avatars, Onboarding, Preferences, Role Protection,
Password Change, Verified Email Change, Personal Data Export, Account Deletion & Audit Logs.

Uses Django's in-memory locmem email backend (EMAIL_PROVIDER='django_test') where email
dispatch is exercised — never claims live external SMTP/Resend delivery.
"""

import io
import json
import os
import re
import tempfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.accounts.constants import (
    ACCOUNT_DELETION_CONFIRMATION_PHRASE,
    AuditAction,
    UserRole,
)
from apps.accounts.models import (
    AccountAuditLog,
    AccountDeletionRequest,
    EmailChangeRequest,
    UserPreferences,
    UserProfile,
)

User = get_user_model()

TEST_EMAIL_SETTINGS = {
    "EMAIL_PROVIDER": "django_test",
    "EMAIL_BACKEND": "django.core.mail.backends.locmem.EmailBackend",
    "DEFAULT_FROM_EMAIL": "no-reply@mailgenius.test",
}

RELAXED_THROTTLES = {
    **settings.REST_FRAMEWORK,
    "DEFAULT_THROTTLE_RATES": {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        "anon": "1000/min",
        "user": "1000/min",
        "auth_register": "200/min",
        "auth_login": "200/min",
        "auth_otp_verify": "200/min",
        "auth_otp_resend": "200/min",
        "auth_password_reset": "200/min",
        "auth_refresh": "200/min",
        "auth_change_password": "200/min",
        "profile_avatar": "200/min",
        "account_email_change": "200/min",
        "account_export": "200/min",
        "account_delete": "200/min",
    },
}

STRONG_PASSWORD = "Valid!Password2026"
NEW_PASSWORD = "Rotated!Password2027"


def _make_image_upload(
    *,
    fmt="PNG",
    filename="avatar.png",
    content_type="image/png",
    size=(120, 120),
    color=(37, 99, 235),
    add_exif=False,
):
    buf = io.BytesIO()
    mode = "RGB" if fmt == "JPEG" else "RGBA"
    if mode == "RGBA":
        color = (*color[:3], 255)
    img = Image.new(mode, size, color)
    save_kwargs = {}
    if add_exif and fmt == "JPEG":
        exif = img.getexif()
        exif[271] = "SecretCameraMake"
        exif[272] = "SecretCameraModel"
        exif[305] = "SecretSoftware 1.0"
        save_kwargs["exif"] = exif.tobytes()
    img.save(buf, format=fmt, **save_kwargs)
    return SimpleUploadedFile(filename, buf.getvalue(), content_type=content_type)


def _extract_otp(message):
    match = re.search(r"\b(\d{6})\b", message.body)
    assert match is not None, f"No 6-digit OTP found in email body: {message.body}"
    return match.group(1)


class Phase6TestBase(TestCase):
    """Shared helper mixin issuing real HttpOnly JWT cookies + CSRF headers."""

    def setUp(self):
        super().setUp()
        cache.clear()
        mail.outbox.clear()

    def _create_verified_user(
        self,
        email="alice@example.com",
        password=STRONG_PASSWORD,
        first_name="Alice",
        last_name="Walker",
        role=UserRole.INDIVIDUAL,
    ):
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=role,
            is_active=True,
            is_email_verified=True,
            email_verified_at=timezone.now(),
        )
        return user

    def _login_client(self, email, password=STRONG_PASSWORD):
        client = APIClient()
        csrf_resp = client.get("/api/v1/auth/csrf/")
        self.assertEqual(csrf_resp.status_code, 200)
        csrf_token = csrf_resp.cookies["csrftoken"].value

        login_resp = client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password, "remember_me": False},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, 200)
        if "csrftoken" in login_resp.cookies:
            csrf_token = login_resp.cookies["csrftoken"].value
        client.defaults["HTTP_X_CSRFTOKEN"] = csrf_token
        return client


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class AutoProvisioningAndRoleProtectionTests(Phase6TestBase):
    """Test automatic profile/preferences creation and backend-only role controls."""

    def test_signal_auto_creates_profile_and_preferences_for_new_user(self):
        user = self._create_verified_user(email="auto@example.com")
        profile = UserProfile.objects.get(user=user)
        prefs = UserPreferences.objects.get(user=user)

        self.assertEqual(user.role, UserRole.INDIVIDUAL)
        self.assertFalse(profile.onboarding_completed)
        self.assertEqual(profile.onboarding_current_step, 1)
        self.assertEqual(profile.version, 1)
        self.assertEqual(prefs.theme, "system")
        self.assertEqual(prefs.default_email_tone, "professional")
        self.assertEqual(prefs.version, 1)

    def test_create_user_rejects_admin_role_and_superuser_defaults_admin(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="badadmin@example.com",
                password=STRONG_PASSWORD,
                role=UserRole.ADMIN,
            )

        admin = User.objects.create_superuser(
            email="rootadmin@example.com",
            password=STRONG_PASSWORD,
            first_name="Root",
            last_name="Admin",
        )
        self.assertEqual(admin.role, UserRole.ADMIN)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.is_staff)

    def test_unauthenticated_access_returns_401_across_all_phase6_endpoints(self):
        anon = APIClient()
        checks = [
            ("get", "/api/v1/profile/"),
            ("patch", "/api/v1/profile/"),
            ("get", "/api/v1/profile/avatar/"),
            ("post", "/api/v1/profile/avatar/"),
            ("delete", "/api/v1/profile/avatar/"),
            ("get", "/api/v1/onboarding/"),
            ("patch", "/api/v1/onboarding/"),
            ("post", "/api/v1/onboarding/complete/"),
            ("get", "/api/v1/preferences/"),
            ("patch", "/api/v1/preferences/"),
            ("post", "/api/v1/auth/change-password/"),
            ("post", "/api/v1/account/email-change/request/"),
            ("post", "/api/v1/account/email-change/confirm/"),
            ("get", "/api/v1/account/export/"),
            ("post", "/api/v1/account/delete/request/"),
            ("post", "/api/v1/account/delete/confirm/"),
        ]
        for method, url in checks:
            resp = getattr(anon, method)(url, {}, format="json")
            self.assertEqual(resp.status_code, 401, f"Expected 401 for {method.upper()} {url}")

    def test_csrf_is_enforced_on_unsafe_cookie_jwt_requests(self):
        user = self._create_verified_user(email="csrf@example.com")
        client = APIClient(enforce_csrf_checks=True)
        csrf_resp = client.get("/api/v1/auth/csrf/")
        csrf_token = csrf_resp.cookies["csrftoken"].value
        login_resp = client.post(
            "/api/v1/auth/login/",
            {"email": user.email, "password": STRONG_PASSWORD, "remember_me": False},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_resp.status_code, 200)

        # Unsafe request without X-CSRFToken must be blocked with 403
        resp = client.patch("/api/v1/profile/", {"city": "Austin"}, format="json")
        self.assertEqual(resp.status_code, 403)

    def test_restricted_fields_and_role_escalation_are_explicitly_rejected(self):
        user = self._create_verified_user(email="tamper@example.com")
        client = self._login_client(user.email)

        for payload in [
            {"role": "admin"},
            {"is_superuser": True},
            {"is_staff": True},
            {"is_email_verified": False},
            {"email": "spoof@example.com"},
            {"user_id": "00000000-0000-0000-0000-000000000000"},
            {"id": "00000000-0000-0000-0000-000000000000"},
        ]:
            resp = client.patch("/api/v1/profile/", payload, format="json")
            self.assertEqual(resp.status_code, 400, f"Payload {payload} must fail with 400")

        prefs_resp = client.patch("/api/v1/preferences/", {"role": "admin"}, format="json")
        self.assertEqual(prefs_resp.status_code, 400)

        onb_resp = client.patch(
            "/api/v1/onboarding/",
            {"profile": {"role": "admin"}},
            format="json",
        )
        self.assertEqual(onb_resp.status_code, 400)

        user.refresh_from_db()
        self.assertEqual(user.role, UserRole.INDIVIDUAL)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertEqual(user.email, "tamper@example.com")


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class ProfileManagementTests(Phase6TestBase):
    """Test profile GET/PATCH, completion, validation, timezone sync, concurrency & isolation."""

    def test_get_and_update_profile_syncs_user_name_and_preferences_timezone(self):
        user = self._create_verified_user(email="prof@example.com")
        client = self._login_client(user.email)

        get_resp = client.get("/api/v1/profile/")
        self.assertEqual(get_resp.status_code, 200)
        initial_profile = get_resp.json()["data"]["profile"]
        self.assertEqual(initial_profile["email"], "prof@example.com")
        self.assertEqual(initial_profile["full_name"], "Alice Walker")
        self.assertEqual(initial_profile["role"], "individual")
        self.assertGreater(initial_profile["profile_completion_percentage"], 0)
        self.assertLess(initial_profile["profile_completion_percentage"], 100)

        patch_resp = client.patch(
            "/api/v1/profile/",
            {
                "expected_version": initial_profile["version"],
                "full_name": "Alicia Rivera-Walker",
                "phone_number": "+1 (415) 555-0192",
                "country": "United States",
                "state": "California",
                "city": "San Francisco",
                "timezone": "America/Los_Angeles",
                "preferred_language": "en",
                "bio": "Principal product designer building communication workflows.",
                "job_title": "Principal Designer",
                "company": "Northstar Labs",
                "industry": "technology",
                "experience_level": "senior",
                "employment_status": "employed_full_time",
                "education_level": "master",
                "use_cases": [
                    "business_communication",
                    "client_communication",
                    "business_communication",
                ],
            },
            format="json",
        )
        self.assertEqual(patch_resp.status_code, 200, patch_resp.content)
        updated = patch_resp.json()["data"]["profile"]
        self.assertEqual(updated["full_name"], "Alicia Rivera-Walker")
        self.assertEqual(updated["first_name"], "Alicia")
        self.assertEqual(updated["last_name"], "Rivera-Walker")
        self.assertEqual(updated["timezone"], "America/Los_Angeles")
        self.assertEqual(
            updated["use_cases"], ["business_communication", "client_communication"]
        )
        self.assertEqual(updated["version"], initial_profile["version"] + 1)
        self.assertGreater(
            updated["profile_completion_percentage"],
            initial_profile["profile_completion_percentage"],
        )

        # Canonical User table updated without duplicate columns
        user.refresh_from_db()
        self.assertEqual(user.get_full_name(), "Alicia Rivera-Walker")

        # Timezone synced with UserPreferences
        prefs = UserPreferences.objects.get(user=user)
        self.assertEqual(prefs.timezone, "America/Los_Angeles")

        # Audit event logged
        self.assertTrue(
            AccountAuditLog.objects.filter(
                user=user, action=AuditAction.PROFILE_UPDATED
            ).exists()
        )

    def test_profile_validation_rejects_bad_timezone_phone_and_use_case(self):
        user = self._create_verified_user(email="val@example.com")
        client = self._login_client(user.email)

        bad_tz = client.patch("/api/v1/profile/", {"timezone": "Mars/Olympus"}, format="json")
        self.assertEqual(bad_tz.status_code, 400)

        bad_phone = client.patch("/api/v1/profile/", {"phone_number": "abc-12"}, format="json")
        self.assertEqual(bad_phone.status_code, 400)

        bad_uc = client.patch(
            "/api/v1/profile/",
            {"use_cases": ["not_a_real_case"]},
            format="json",
        )
        self.assertEqual(bad_uc.status_code, 400)

    def test_profile_optimistic_concurrency_returns_409_on_stale_version(self):
        user = self._create_verified_user(email="conflict@example.com")
        client = self._login_client(user.email)

        r1 = client.patch(
            "/api/v1/profile/",
            {"expected_version": 1, "city": "Seattle"},
            format="json",
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["data"]["profile"]["version"], 2)

        r2 = client.patch(
            "/api/v1/profile/",
            {"expected_version": 1, "city": "Denver"},
            format="json",
        )
        self.assertEqual(r2.status_code, 409)
        profile = UserProfile.objects.get(user=user)
        self.assertEqual(profile.city, "Seattle")

    def test_cross_user_profile_isolation(self):
        alice = self._create_verified_user(email="iso-alice@example.com", first_name="Alice")
        bob = self._create_verified_user(email="iso-bob@example.com", first_name="Bob")
        alice_client = self._login_client(alice.email)
        bob_client = self._login_client(bob.email)

        alice_client.patch(
            "/api/v1/profile/",
            {"bio": "Alice private bio", "company": "AliceCorp"},
            format="json",
        )

        bob_resp = bob_client.get("/api/v1/profile/")
        self.assertEqual(bob_resp.status_code, 200)
        bob_data = bob_resp.json()["data"]["profile"]
        self.assertEqual(bob_data["email"], "iso-bob@example.com")
        self.assertNotIn("Alice private bio", json.dumps(bob_data))
        self.assertEqual(bob_data["company"], "")

        # Bob attempting to specify Alice's user_id is rejected
        tamper = bob_client.patch(
            "/api/v1/profile/",
            {"user_id": str(alice.id), "bio": "Hacked"},
            format="json",
        )
        self.assertEqual(tamper.status_code, 400)
        self.assertEqual(UserProfile.objects.get(user=alice).bio, "Alice private bio")


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class AvatarUploadTests(Phase6TestBase):
    """Test private avatar upload, EXIF strip, replacement cleanup, delete & security checks."""

    def setUp(self):
        super().setUp()
        self._tmpdir = tempfile.TemporaryDirectory(prefix="mg_test_media_")
        self._override = override_settings(MEDIA_ROOT=self._tmpdir.name)
        self._override.enable()

    def tearDown(self):
        self._override.disable()
        self._tmpdir.cleanup()
        super().tearDown()

    def test_upload_jpg_png_webp_strips_exif_uses_uuid_and_streams_privately(self):
        user = self._create_verified_user(email="av@example.com")
        other = self._create_verified_user(email="av-other@example.com")
        client = self._login_client(user.email)
        other_client = self._login_client(other.email)

        # No avatar yet -> 404
        empty_get = client.get("/api/v1/profile/avatar/")
        self.assertEqual(empty_get.status_code, 404)

        # 1. JPEG with EXIF metadata and path-traversal filename
        jpg = _make_image_upload(
            fmt="JPEG",
            filename="../../evil_name.jpg",
            content_type="image/jpeg",
            size=(800, 600),
            add_exif=True,
        )
        r_jpg = client.post("/api/v1/profile/avatar/", {"avatar": jpg}, format="multipart")
        self.assertEqual(r_jpg.status_code, 200)
        profile = UserProfile.objects.get(user=user)
        first_key = profile.avatar_storage_key
        self.assertTrue(first_key.startswith(f"avatars/{user.id}/"))
        self.assertTrue(first_key.endswith(".jpg"))
        self.assertNotIn("evil_name", first_key)
        self.assertNotIn("..", first_key)

        stored_path = Path(self._tmpdir.name) / first_key
        self.assertTrue(stored_path.exists())
        raw_bytes = stored_path.read_bytes()
        self.assertNotIn(b"SecretCameraMake", raw_bytes)
        self.assertNotIn(b"SecretSoftware", raw_bytes)

        # Resized within 512x512 max dimension
        with Image.open(stored_path) as saved_img:
            self.assertLessEqual(saved_img.width, 512)
            self.assertLessEqual(saved_img.height, 512)

        # Authenticated owner can stream private avatar with nosniff
        stream = client.get("/api/v1/profile/avatar/")
        self.assertEqual(stream.status_code, 200)
        self.assertEqual(stream["X-Content-Type-Options"], "nosniff")
        self.assertEqual(stream["Content-Type"], "image/jpeg")
        self.assertEqual(stream.content, raw_bytes)

        # Other user gets 404 (cannot view Alice's avatar)
        other_stream = other_client.get("/api/v1/profile/avatar/")
        self.assertEqual(other_stream.status_code, 404, other_stream.content)

        # 2. Replace with PNG -> old JPEG cleaned up
        png = _make_image_upload(fmt="PNG", filename="pic.png", content_type="image/png")
        r_png = client.post("/api/v1/profile/avatar/", {"avatar": png}, format="multipart")
        self.assertEqual(r_png.status_code, 200)
        profile.refresh_from_db()
        second_key = profile.avatar_storage_key
        self.assertNotEqual(first_key, second_key)
        self.assertTrue(second_key.endswith(".png"))
        self.assertFalse((Path(self._tmpdir.name) / first_key).exists())
        self.assertTrue((Path(self._tmpdir.name) / second_key).exists())

        # 3. Replace with WebP
        webp = _make_image_upload(fmt="WEBP", filename="pic.webp", content_type="image/webp")
        r_webp = client.post("/api/v1/profile/avatar/", {"avatar": webp}, format="multipart")
        self.assertEqual(r_webp.status_code, 200)
        profile.refresh_from_db()
        third_key = profile.avatar_storage_key
        self.assertTrue(third_key.endswith(".webp"))
        self.assertFalse((Path(self._tmpdir.name) / second_key).exists())

        # 4. DELETE removes file and clears metadata
        r_del = client.delete("/api/v1/profile/avatar/")
        self.assertEqual(r_del.status_code, 200)
        self.assertIsNone(r_del.json()["data"]["profile"]["avatar_url"])
        profile.refresh_from_db()
        self.assertEqual(profile.avatar_storage_key, "")
        self.assertFalse((Path(self._tmpdir.name) / third_key).exists())

    def test_avatar_rejects_svg_fake_image_gif_and_oversized_files(self):
        user = self._create_verified_user(email="avbad@example.com")
        client = self._login_client(user.email)

        # SVG script vector rejected
        svg = SimpleUploadedFile(
            "xss.svg",
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            content_type="image/svg+xml",
        )
        self.assertEqual(
            client.post("/api/v1/profile/avatar/", {"avatar": svg}, format="multipart").status_code,
            400,
        )

        # Executable extension rejected
        exe = SimpleUploadedFile("bad.exe", b"MZ\x90\x00", content_type="application/octet-stream")
        self.assertEqual(
            client.post("/api/v1/profile/avatar/", {"avatar": exe}, format="multipart").status_code,
            400,
        )

        # Text bytes masquerading as .jpg with image/jpeg MIME rejected
        fake_jpg = SimpleUploadedFile(
            "fake.jpg",
            b"<?php echo 'not an image'; ?>",
            content_type="image/jpeg",
        )
        self.assertEqual(
            client.post(
                "/api/v1/profile/avatar/", {"avatar": fake_jpg}, format="multipart"
            ).status_code,
            400,
        )

        # GIF rejected (only JPG/PNG/WebP allowed)
        gif_buf = io.BytesIO()
        Image.new("RGB", (10, 10), (0, 0, 0)).save(gif_buf, format="GIF")
        gif = SimpleUploadedFile("anim.gif", gif_buf.getvalue(), content_type="image/gif")
        self.assertEqual(
            client.post("/api/v1/profile/avatar/", {"avatar": gif}, format="multipart").status_code,
            400,
        )

        # Oversized file rejected
        with override_settings(AVATAR_MAX_SIZE_BYTES=512):
            big_png = _make_image_upload(size=(300, 300))
            self.assertGreater(big_png.size, 512)
            resp = client.post("/api/v1/profile/avatar/", {"avatar": big_png}, format="multipart")
            self.assertEqual(resp.status_code, 400)


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class OnboardingAndPreferencesTests(Phase6TestBase):
    """Test multi-step onboarding persistence, skip, restart, completion, and preferences."""

    def test_onboarding_progress_skip_complete_and_explicit_restart(self):
        user = self._create_verified_user(email="onb@example.com")
        client = self._login_client(user.email)

        init = client.get("/api/v1/onboarding/")
        self.assertEqual(init.status_code, 200)
        self.assertFalse(init.json()["data"]["onboarding_completed"])
        self.assertEqual(init.json()["data"]["current_step"], 1)
        self.assertEqual(init.json()["data"]["total_steps"], 6)

        # Save step 2 + step 3 skipped
        step_resp = client.patch(
            "/api/v1/onboarding/",
            {
                "current_step": 4,
                "skipped_steps": [3],
                "profile": {
                    "full_name": "Alice Onboarded",
                    "country": "Canada",
                    "timezone": "America/Toronto",
                    "preferred_language": "en",
                    "use_cases": ["job_applications", "follow_up_emails"],
                },
                "preferences": {
                    "default_email_tone": "formal",
                    "default_email_length": "short",
                },
            },
            format="json",
        )
        self.assertEqual(step_resp.status_code, 200, step_resp.content)
        self.assertEqual(step_resp.json()["data"]["current_step"], 4)
        self.assertEqual(step_resp.json()["data"]["skipped_steps"], [3])

        # Refresh persistence check
        reloaded = client.get("/api/v1/onboarding/").json()["data"]
        self.assertEqual(reloaded["current_step"], 4)
        self.assertEqual(reloaded["profile"]["country"], "Canada")
        self.assertEqual(reloaded["preferences"]["default_email_tone"], "formal")

        # Complete onboarding
        done = client.post(
            "/api/v1/onboarding/complete/",
            {
                "preferences": {
                    "theme": "dark",
                    "date_format": "YYYY-MM-DD",
                    "time_format": "24h",
                }
            },
            format="json",
        )
        self.assertEqual(done.status_code, 200)
        self.assertTrue(done.json()["data"]["onboarding_completed"])
        self.assertIsNotNone(done.json()["data"]["onboarding_completed_at"])
        self.assertTrue(done.json()["data"]["user"]["onboarding_completed"])

        # /auth/me/ reflects onboarding_completed=True
        me = client.get("/api/v1/auth/me/").json()["data"]["user"]
        self.assertTrue(me["onboarding_completed"])

        # Explicit restart resets step and completion flag
        restarted = client.patch(
            "/api/v1/onboarding/",
            {"restart": True},
            format="json",
        )
        self.assertEqual(restarted.status_code, 200)
        self.assertFalse(restarted.json()["data"]["onboarding_completed"])
        self.assertEqual(restarted.json()["data"]["current_step"], 1)

    def test_onboarding_complete_requires_non_blank_full_name(self):
        user = self._create_verified_user(
            email="noname@example.com", first_name="", last_name=""
        )
        client = self._login_client(user.email)
        resp = client.post("/api/v1/onboarding/complete/", {}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_preferences_ai_writing_app_and_notifications_persist_and_validate(self):
        user = self._create_verified_user(email="prefs@example.com")
        client = self._login_client(user.email)

        # Custom tone requires description when explicitly cleared
        bad_custom = client.patch(
            "/api/v1/preferences/",
            {"default_email_tone": "custom", "custom_tone_description": "   "},
            format="json",
        )
        self.assertEqual(bad_custom.status_code, 400)

        save = client.patch(
            "/api/v1/preferences/",
            {
                "expected_version": 1,
                "default_email_tone": "custom",
                "custom_tone_description": "Warm, direct, data-backed executive tone",
                "default_email_length": "medium",
                "preferred_writing_language": "es",
                "formality_preference": "balanced",
                "writing_style": "clear_direct",
                "signature_behavior": "include_default",
                "default_signature_text": "Best regards,\nAlice",
                "theme": "dark",
                "interface_language": "en",
                "timezone": "Europe/London",
                "date_format": "DD/MM/YYYY",
                "time_format": "24h",
                "email_notifications": False,
                "product_updates": True,
                "security_notifications": True,
                "usage_alerts": False,
                "scheduled_email_reminders": True,
                "follow_up_reminders": False,
            },
            format="json",
        )
        self.assertEqual(save.status_code, 200, save.content)
        data = save.json()["data"]["preferences"]
        self.assertEqual(data["default_email_tone"], "custom")
        self.assertEqual(data["theme"], "dark")
        self.assertEqual(data["timezone"], "Europe/London")
        self.assertFalse(data["email_notifications"])
        self.assertTrue(data["product_updates"])
        self.assertFalse(data["usage_alerts"])
        self.assertEqual(data["version"], 2)

        # Synced timezone to profile
        self.assertEqual(UserProfile.objects.get(user=user).timezone, "Europe/London")

        # Stale version rejected with 409
        stale = client.patch(
            "/api/v1/preferences/",
            {"expected_version": 1, "theme": "light"},
            format="json",
        )
        self.assertEqual(stale.status_code, 409)


@override_settings(**TEST_EMAIL_SETTINGS, REST_FRAMEWORK=RELAXED_THROTTLES)
class AccountSecurityPrivacyTests(Phase6TestBase):
    """Test password change, verified email change, safe JSON export, and 2-step deletion."""

    def test_change_password_validation_argon2_hash_and_session_revocation(self):
        user = self._create_verified_user(email="pw@example.com")
        client1 = self._login_client(user.email)
        client2 = self._login_client(user.email)

        old_refresh_count = OutstandingToken.objects.filter(user=user).count()
        self.assertGreaterEqual(old_refresh_count, 2)

        # Wrong current password
        bad_curr = client1.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": "Wrong!Password999",
                "new_password": NEW_PASSWORD,
                "confirm_password": NEW_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(bad_curr.status_code, 400)

        # Mismatched confirm password
        bad_match = client1.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": STRONG_PASSWORD,
                "new_password": NEW_PASSWORD,
                "confirm_password": "Different!Password2027",
            },
            format="json",
        )
        self.assertEqual(bad_match.status_code, 400)

        # Identical password rejected
        same_pw = client1.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": STRONG_PASSWORD,
                "new_password": STRONG_PASSWORD,
                "confirm_password": STRONG_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(same_pw.status_code, 400)

        # Valid password change keeping current session
        ok = client1.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": STRONG_PASSWORD,
                "new_password": NEW_PASSWORD,
                "confirm_password": NEW_PASSWORD,
                "keep_current_session": True,
            },
            format="json",
        )
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["data"]["password_changed"])
        self.assertTrue(ok.json()["data"]["session_kept"])

        user.refresh_from_db()
        self.assertTrue(user.password.startswith("argon2$"))
        self.assertTrue(user.check_password(NEW_PASSWORD))
        self.assertGreaterEqual(
            BlacklistedToken.objects.filter(token__user=user).count(),
            old_refresh_count,
        )

        # Other device's refresh token is revoked
        r_refresh = client2.post("/api/v1/auth/refresh/", {}, format="json")
        self.assertEqual(r_refresh.status_code, 401)

        # Sign out all sessions option clears auth cookies
        ok_clear = client1.post(
            "/api/v1/auth/change-password/",
            {
                "current_password": NEW_PASSWORD,
                "new_password": "Third!StrongPassword2028",
                "confirm_password": "Third!StrongPassword2028",
                "keep_current_session": False,
            },
            format="json",
        )
        self.assertEqual(ok_clear.status_code, 200)
        self.assertFalse(ok_clear.json()["data"]["session_kept"])

    def test_verified_email_change_flow_and_fail_closed_unconfigured_provider(self):
        user = self._create_verified_user(email="old@example.com")
        taken = self._create_verified_user(email="taken@example.com")
        client = self._login_client(user.email)

        # Fail closed with 503 if EMAIL_PROVIDER is unconfigured
        with override_settings(EMAIL_PROVIDER="unconfigured"):
            unconf = client.post(
                "/api/v1/account/email-change/request/",
                {"current_password": STRONG_PASSWORD, "new_email": "new@example.com"},
                format="json",
            )
            self.assertEqual(unconf.status_code, 503)

        # Wrong password rejected
        wrong_pw = client.post(
            "/api/v1/account/email-change/request/",
            {"current_password": "Wrong!Password1", "new_email": "new@example.com"},
            format="json",
        )
        self.assertEqual(wrong_pw.status_code, 400)

        # Duplicate email rejected with 409
        dup = client.post(
            "/api/v1/account/email-change/request/",
            {"current_password": STRONG_PASSWORD, "new_email": taken.email},
            format="json",
        )
        self.assertEqual(dup.status_code, 409)

        # Valid request leaves User.email unchanged until OTP verified
        mail.outbox.clear()
        req = client.post(
            "/api/v1/account/email-change/request/",
            {"current_password": STRONG_PASSWORD, "new_email": "New.Email@Example.com"},
            format="json",
        )
        self.assertEqual(req.status_code, 200)
        self.assertEqual(req.json()["data"]["pending_email"], "new.email@example.com")

        user.refresh_from_db()
        self.assertEqual(user.email, "old@example.com")

        # OTP sent to new email; security notice sent to old email
        recipients = [m.to[0] for m in mail.outbox]
        self.assertIn("new.email@example.com", recipients)
        self.assertIn("old@example.com", recipients)
        otp_email = next(m for m in mail.outbox if m.to == ["new.email@example.com"])
        otp_code = _extract_otp(otp_email)

        # OTP hash stored, never plaintext
        record = EmailChangeRequest.objects.get(user=user, consumed_at__isnull=True)
        self.assertNotIn(otp_code, record.code_hash)

        # Wrong OTP rejected
        bad_otp = client.post(
            "/api/v1/account/email-change/confirm/",
            {"otp": "000000" if otp_code != "000000" else "999999"},
            format="json",
        )
        self.assertEqual(bad_otp.status_code, 400)

        # Confirm with valid OTP updates email and notifies old email
        mail.outbox.clear()
        confirm = client.post(
            "/api/v1/account/email-change/confirm/",
            {"otp": otp_code},
            format="json",
        )
        self.assertEqual(confirm.status_code, 200)
        self.assertEqual(confirm.json()["data"]["user"]["email"], "new.email@example.com")

        user.refresh_from_db()
        self.assertEqual(user.email, "new.email@example.com")
        self.assertTrue(any(m.to == ["old@example.com"] for m in mail.outbox))

    def test_expired_email_change_otp_is_rejected(self):
        user = self._create_verified_user(email="exp@example.com")
        client = self._login_client(user.email)

        req = client.post(
            "/api/v1/account/email-change/request/",
            {"current_password": STRONG_PASSWORD, "new_email": "exp-new@example.com"},
            format="json",
        )
        self.assertEqual(req.status_code, 200)
        otp_email = next(m for m in mail.outbox if m.to == ["exp-new@example.com"])
        otp_code = _extract_otp(otp_email)

        EmailChangeRequest.objects.filter(user=user).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        resp = client.post(
            "/api/v1/account/email-change/confirm/",
            {"otp": otp_code},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        user.refresh_from_db()
        self.assertEqual(user.email, "exp@example.com")

    def test_personal_data_export_excludes_all_secrets_and_isolates_owner(self):
        alice = self._create_verified_user(email="exp-alice@example.com")
        bob = self._create_verified_user(email="exp-bob@example.com")
        UserProfile.objects.filter(user=bob).update(bio="BOB_TOP_SECRET_BIO")

        client = self._login_client(alice.email)
        client.patch("/api/v1/profile/", {"bio": "Alice own bio"}, format="json")

        # Trigger pending email change to ensure its hash/salt never leak into export
        client.post(
            "/api/v1/account/email-change/request/",
            {"current_password": STRONG_PASSWORD, "new_email": "exp-alice2@example.com"},
            format="json",
        )

        resp = client.get("/api/v1/account/export/")
        self.assertEqual(resp.status_code, 200)
        export_data = resp.json()["data"]["export"]
        serialized = json.dumps(export_data)
        without_notice = json.dumps({k: v for k, v in export_data.items() if k != "notice"})

        self.assertIn("exp-alice@example.com", serialized)
        self.assertIn("Alice own bio", serialized)
        self.assertNotIn("BOB_TOP_SECRET_BIO", serialized)
        self.assertNotIn("exp-bob@example.com", serialized)
        for forbidden in ("argon2", "code_hash", "token_hash", "salt", STRONG_PASSWORD.lower()):
            self.assertNotIn(forbidden, serialized.lower())
        self.assertNotIn("password", without_notice.lower())
        self.assertNotIn(alice.password, serialized)

        # Attachment download mode
        dl = client.get("/api/v1/account/export/?download=1")
        self.assertEqual(dl.status_code, 200)
        self.assertIn("attachment; filename=", dl["Content-Disposition"])
        self.assertEqual(dl["X-Content-Type-Options"], "nosniff")
        parsed_dl = json.loads(dl.content.decode("utf-8"))
        self.assertEqual(parsed_dl["account"]["email"], "exp-alice@example.com")

    def test_account_deletion_two_step_confirmation_scrubs_pii_and_preserves_audit(self):
        with tempfile.TemporaryDirectory(prefix="mg_del_media_") as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                user = self._create_verified_user(email="bye@example.com")
                client = self._login_client(user.email)

                # Populate profile + upload avatar
                client.patch(
                    "/api/v1/profile/",
                    {
                        "phone_number": "+14155550101",
                        "bio": "Will be scrubbed",
                        "company": "OldCorp",
                    },
                    format="json",
                )
                avatar_file = _make_image_upload()
                up = client.post(
                    "/api/v1/profile/avatar/", {"avatar": avatar_file}, format="multipart"
                )
                self.assertEqual(up.status_code, 200)
                avatar_key = UserProfile.objects.get(user=user).avatar_storage_key
                self.assertTrue(os.path.exists(os.path.join(tmpdir, avatar_key)))

                # Step 1 rejects wrong password
                bad_step1 = client.post(
                    "/api/v1/account/delete/request/",
                    {"current_password": "Wrong!Password9"},
                    format="json",
                )
                self.assertEqual(bad_step1.status_code, 400)

                # Step 1 succeeds and stores hashed token (never plaintext)
                step1 = client.post(
                    "/api/v1/account/delete/request/",
                    {"current_password": STRONG_PASSWORD, "reason": "Switching tools"},
                    format="json",
                )
                self.assertEqual(step1.status_code, 200)
                token = step1.json()["data"]["confirmation_token"]
                self.assertEqual(
                    step1.json()["data"]["required_phrase"],
                    ACCOUNT_DELETION_CONFIRMATION_PHRASE,
                )
                del_record = AccountDeletionRequest.objects.get(
                    user=user, confirmed_at__isnull=True
                )
                self.assertNotIn(token, del_record.token_hash)

                # Step 2 rejects wrong phrase
                bad_phrase = client.post(
                    "/api/v1/account/delete/confirm/",
                    {
                        "current_password": STRONG_PASSWORD,
                        "confirmation_token": token,
                        "confirmation_phrase": "delete my account",
                    },
                    format="json",
                )
                self.assertEqual(bad_phrase.status_code, 400)

                # Step 2 rejects wrong token
                bad_tok = client.post(
                    "/api/v1/account/delete/confirm/",
                    {
                        "current_password": STRONG_PASSWORD,
                        "confirmation_token": "x" * 32,
                        "confirmation_phrase": ACCOUNT_DELETION_CONFIRMATION_PHRASE,
                    },
                    format="json",
                )
                self.assertEqual(bad_tok.status_code, 400)

                # Step 2 succeeds with valid password, token, and exact phrase
                with self.captureOnCommitCallbacks(execute=True):
                    step2 = client.post(
                        "/api/v1/account/delete/confirm/",
                        {
                            "current_password": STRONG_PASSWORD,
                            "confirmation_token": token,
                            "confirmation_phrase": ACCOUNT_DELETION_CONFIRMATION_PHRASE,
                        },
                        format="json",
                    )
                self.assertEqual(step2.status_code, 200)
                self.assertTrue(step2.json()["data"]["deleted"])

                user.refresh_from_db()
                self.assertFalse(user.is_active)
                self.assertIsNotNone(user.deleted_at)
                self.assertIsNotNone(user.deletion_scheduled_purge_at)
                self.assertEqual(user.account_status, "pending_deletion")

                profile = UserProfile.objects.get(user=user)
                self.assertEqual(profile.phone_number, "")
                self.assertEqual(profile.bio, "")
                self.assertEqual(profile.company, "")
                self.assertEqual(profile.avatar_storage_key, "")
                self.assertFalse(os.path.exists(os.path.join(tmpdir, avatar_key)))

                # Subsequent login & API access blocked
                login_again = APIClient().post(
                    "/api/v1/auth/login/",
                    {"email": "bye@example.com", "password": STRONG_PASSWORD},
                    format="json",
                )
                self.assertIn(login_again.status_code, (400, 401, 403))

                # Immutable audit trail preserved
                self.assertTrue(
                    AccountAuditLog.objects.filter(
                        user_id_snapshot=user.id,
                        action=AuditAction.ACCOUNT_DELETION_CONFIRMED,
                    ).exists()
                )
