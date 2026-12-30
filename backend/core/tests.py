"""Automated tests for health/readiness endpoints, DRF foundation, config, and logging."""

import logging
import os
from io import StringIO
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.management import call_command
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework import exceptions as drf_exceptions
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from core.env import (
    build_postgres_database_config,
    parse_postgres_url,
    validate_production_secret_key,
)
from core.exceptions import custom_exception_handler
from core.logging import SensitiveDataFilter, redact_sensitive_text
from core.pagination import StandardResultsSetPagination
from core.responses import error_response, is_enveloped, success_response
from core.validators import validate_no_crlf


class HealthEndpointTests(TestCase):
    """Verify real liveness and database readiness endpoints."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    @override_settings(CORS_ALLOWED_ORIGINS=["http://localhost:5173"])
    def test_health_endpoint_root_and_v1(self):
        for url in ("/health/", "/api/v1/health/"):
            response = self.client.get(url, HTTP_ORIGIN="http://localhost:5173")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.json(),
                {"status": "healthy", "service": "mailgenius-backend"},
            )
            self.assertEqual(response["Access-Control-Allow-Origin"], "http://localhost:5173")
            self.assertIn("X-Request-ID", response)

    def test_health_disallows_untrusted_cors_origin(self):
        response = self.client.get("/health/", HTTP_ORIGIN="https://evil.example")
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Access-Control-Allow-Origin", response)

    def test_readiness_endpoint_returns_200_when_db_ok(self):
        for url in ("/health/ready/", "/api/v1/health/ready/"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.json(),
                {
                    "status": "ready",
                    "service": "mailgenius-backend",
                    "checks": {"database": "ok"},
                },
            )

    def test_readiness_endpoint_returns_503_without_leaking_credentials_on_db_failure(self):
        secret_dsn = "postgresql://admin:SuperSecretDbPass99@internal-db.local:5432/mailgenius_db"
        mock_conn = MagicMock()
        mock_conn.cursor.side_effect = DatabaseError(f"Connection failed for {secret_dsn}")

        mock_connections = MagicMock()
        mock_connections.__getitem__.return_value = mock_conn
        with patch("core.views.connections", mock_connections):
            response = self.client.get("/health/ready/")

        self.assertEqual(response.status_code, 503)
        body_text = response.content.decode("utf-8")
        self.assertEqual(
            response.json(),
            {
                "status": "not_ready",
                "service": "mailgenius-backend",
                "checks": {"database": "unavailable"},
            },
        )
        self.assertNotIn("SuperSecretDbPass99", body_text)
        self.assertNotIn("internal-db.local", body_text)

    def test_request_id_echoes_safe_header_and_replaces_unsafe_header(self):
        safe_resp = self.client.get("/health/", HTTP_X_REQUEST_ID="trace_12345678")
        self.assertEqual(safe_resp["X-Request-ID"], "trace_12345678")

        unsafe_resp = self.client.get("/health/", HTTP_X_REQUEST_ID="bad\r\nid with spaces")
        self.assertTrue(unsafe_resp["X-Request-ID"].startswith("req_"))


class ResponseAndExceptionHandlerTests(SimpleTestCase):
    """Verify standardized API envelopes, pagination, and safe error handling."""

    def test_success_response_does_not_double_wrap(self):
        first = success_response(data={"id": 1}, message="Created", status_code=201)
        self.assertTrue(is_enveloped(first.data))
        self.assertEqual(first.data["success"], True)
        self.assertEqual(first.data["data"], {"id": 1})
        self.assertIsNone(first.data["errors"])

        second = success_response(data=first.data)
        self.assertEqual(second.data, first.data)

    def test_error_response_shape(self):
        resp = error_response(
            message="Validation failed",
            errors={"email": ["A valid email address is required."]},
            status_code=400,
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.data,
            {
                "success": False,
                "message": "Validation failed",
                "data": None,
                "errors": {"email": ["A valid email address is required."]},
            },
        )

    def test_custom_exception_handler_validation_error(self):
        exc = drf_exceptions.ValidationError({"email": ["A valid email address is required."]})
        resp = custom_exception_handler(exc, {"request": None})
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["message"], "Validation failed")
        self.assertIn("email", resp.data["errors"])

    def test_custom_exception_handler_not_found(self):
        exc = drf_exceptions.NotFound()
        resp = custom_exception_handler(exc, {"request": None})
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["errors"]["code"], "NOT_FOUND")

    def test_custom_exception_handler_hides_unhandled_exception_details(self):
        exc = RuntimeError("SECRET_SQL_TOKEN=leaked-value-xyz")
        with self.assertLogs("mailgenius.exceptions", level="ERROR"):
            resp = custom_exception_handler(exc, {"request": None})
        self.assertEqual(resp.status_code, 500)
        self.assertFalse(resp.data["success"])
        self.assertEqual(resp.data["errors"]["code"], "INTERNAL_ERROR")
        self.assertNotIn("leaked-value-xyz", str(resp.data))

    def test_custom_exception_handler_database_error_returns_503(self):
        exc = DatabaseError("password=topsecret")
        with self.assertLogs("mailgenius.exceptions", level="ERROR"):
            resp = custom_exception_handler(exc, {"request": None})
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.data["errors"]["code"], "SERVICE_UNAVAILABLE")
        self.assertNotIn("topsecret", str(resp.data))

    def test_standard_pagination_envelope(self):
        factory = APIRequestFactory()
        drf_request = Request(factory.get("/api/v1/items/?page=2&page_size=10"))
        paginator = StandardResultsSetPagination()
        page_items = paginator.paginate_queryset(list(range(25)), drf_request)
        resp = paginator.get_paginated_response(page_items)
        self.assertTrue(resp.data["success"])
        self.assertEqual(resp.data["data"]["items"], list(range(10, 20)))
        self.assertEqual(
            resp.data["data"]["pagination"],
            {
                "page": 2,
                "page_size": 10,
                "total_items": 25,
                "total_pages": 3,
                "has_next": True,
                "has_previous": True,
            },
        )


class SecurityAndConfigTests(SimpleTestCase):
    """Verify PostgreSQL config builders, secret validation, validators, and log redaction."""

    def test_postgres_url_parsing_and_rejection_of_sqlite(self):
        parsed = parse_postgres_url(
            "postgresql://mg_user:s3cret@db.internal:5433/mailgenius_db?sslmode=require"
        )
        self.assertEqual(parsed["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(parsed["NAME"], "mailgenius_db")
        self.assertEqual(parsed["USER"], "mg_user")
        self.assertEqual(parsed["HOST"], "db.internal")
        self.assertEqual(parsed["PORT"], "5433")
        self.assertEqual(parsed["OPTIONS"]["sslmode"], "require")
        self.assertTrue(parsed["CONN_HEALTH_CHECKS"])

        with self.assertRaises(ImproperlyConfigured):
            parse_postgres_url("sqlite:///db.sqlite3")

    def test_build_postgres_from_individual_db_vars_and_defaults(self):
        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": "",
                "DB_NAME": "mailgenius_db",
                "DB_USER": "mg_app",
                "DB_PASSWORD": "local-test-password",
                "DB_HOST": "127.0.0.1",
                "DB_PORT": "5432",
            },
            clear=False,
        ):
            cfg = build_postgres_database_config(require_explicit=True)
        self.assertEqual(cfg["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(cfg["NAME"], "mailgenius_db")
        self.assertEqual(cfg["USER"], "mg_app")
        self.assertEqual(cfg["HOST"], "127.0.0.1")

    def test_build_postgres_require_explicit_fails_when_missing(self):
        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": "",
                "DB_NAME": "",
                "DB_USER": "",
                "DB_PASSWORD": "",
                "DB_HOST": "",
            },
            clear=False,
        ):
            with self.assertRaises(ImproperlyConfigured) as ctx:
                build_postgres_database_config(require_explicit=True)
        self.assertIn("DB_NAME", str(ctx.exception))
        self.assertIn("DB_PASSWORD", str(ctx.exception))

    def test_production_secret_key_validation(self):
        for weak in ("", "replace-with-local-development-secret", "short-key"):
            with self.assertRaises(ImproperlyConfigured):
                validate_production_secret_key(weak)
        strong = "a" * 40
        self.assertEqual(validate_production_secret_key(strong), strong)

    def test_sensitive_data_log_redaction(self):
        raw = (
            "Failed call password=MySecret123 Authorization: Bearer eyJhbGciOiJIUzI1NiJ9 "
            "otp=482910 dsn=postgresql://user:DbPass42@host:5432/mailgenius_db "
            "refresh_token=tok_abc123"
        )
        cleaned = redact_sensitive_text(raw)
        for leaked in ("MySecret123", "eyJhbGciOiJIUzI1NiJ9", "482910", "DbPass42", "tok_abc123"):
            self.assertNotIn(leaked, cleaned)
        self.assertIn("[REDACTED]", cleaned)

        flt = SensitiveDataFilter()
        record = logging.LogRecord(
            "test",
            logging.INFO,
            __file__,
            1,
            "api_key=%s",
            ("AIzaFake",),
            None,
        )
        flt.filter(record)
        self.assertEqual(record.getMessage(), "api_key=[REDACTED]")
        self.assertNotIn("AIzaFake", record.getMessage())

    def test_validate_no_crlf(self):
        validate_no_crlf("Clean Subject Line")
        with self.assertRaises(ValidationError):
            validate_no_crlf("Injected\r\nBcc: attacker@example.com")

    def test_django_system_checks_pass(self):
        out = StringIO()
        call_command("check", stdout=out)


class MigrationConsistencyTests(TestCase):
    """Verify migration graph and applied history against PostgreSQL."""

    def test_no_pending_uncreated_migrations(self):
        out = StringIO()
        call_command("makemigrations", "--check", "--dry-run", stdout=out)


class SingleDomainSpaRoutingTests(TestCase):
    """Verify single-domain Django + React SPA routing, static assets, and API isolation."""

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_spa_routes_assets_trailing_slashes_and_api_404_isolation(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmpdir:
            dist = Path(tmpdir)
            (dist / "assets").mkdir(parents=True)
            (dist / "src" / "assets").mkdir(parents=True)
            (dist / "index.html").write_text(
                "<!doctype html><html><body><div id='root'>MailGenius SPA</div></body></html>",
                encoding="utf-8",
            )
            (dist / "assets" / "app-123.js").write_text(
                "console.log('mailgenius-bundle');",
                encoding="utf-8",
            )
            (dist / "src" / "assets" / "logo.txt").write_text("logo", encoding="utf-8")

            with override_settings(FRONTEND_DIST_DIR=dist, SERVE_FRONTEND_SPA=None):
                for route in ("/", "/login", "/app/dashboard", "/admin", "/admin/users"):
                    resp = self.client.get(route)
                    self.assertEqual(resp.status_code, 200, f"Expected 200 for SPA route {route}")
                    self.assertIn(b"MailGenius SPA", resp.content)
                    self.assertIn("no-store", resp.headers.get("Cache-Control", ""))
                    self.assertIn("csrftoken", resp.cookies)

                asset_resp = self.client.get("/assets/app-123.js")
                self.assertEqual(asset_resp.status_code, 200)
                self.assertIn(b"mailgenius-bundle", b"".join(asset_resp.streaming_content))
                self.assertEqual(asset_resp.headers.get("X-Content-Type-Options"), "nosniff")

                src_asset_resp = self.client.get("/src/assets/logo.txt")
                self.assertEqual(src_asset_resp.status_code, 200)
                self.assertEqual(b"".join(src_asset_resp.streaming_content), b"logo")

                # Missing static assets or traversal attempts never fall back to index.html
                self.assertEqual(self.client.get("/assets/missing.js").status_code, 404)
                self.assertEqual(self.client.get("/assets/../index.html").status_code, 404)
                self.assertEqual(self.client.get("/favicon.ico").status_code, 404)

                # API endpoints remain strictly served by Django JSON handlers, never React SPA
                demo_cfg = self.client.get("/api/v1/auth/demo-config/")
                self.assertEqual(demo_cfg.status_code, 200)
                self.assertTrue(demo_cfg.json()["success"])

                # Missing trailing slash on API GET triggers Django APPEND_SLASH redirect, not SPA HTML
                no_slash = self.client.get("/api/v1/auth/demo-config")
                self.assertEqual(no_slash.status_code, 301)
                self.assertTrue(no_slash["Location"].endswith("/api/v1/auth/demo-config/"))

                # Unknown API routes return Django JSON 404 envelope, never React NotFoundPage HTML
                for unknown_path in ("/api/v1/route-does-not-exist/", "/api/unknown"):
                    unknown_api = self.client.get(unknown_path)
                    self.assertEqual(unknown_api.status_code, 404)
                    self.assertEqual(unknown_api.json()["errors"]["code"], "NOT_FOUND")

            with override_settings(FRONTEND_DIST_DIR=dist, SERVE_FRONTEND_SPA=False):
                disabled = self.client.get("/")
                self.assertEqual(disabled.status_code, 404)
                self.assertEqual(disabled.json()["errors"]["code"], "NOT_FOUND")

