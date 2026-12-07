"""Automated tests for the foundational custom User model, manager, constraints, and Admin."""

import uuid

from django.contrib import admin
from django.contrib.admin.models import ADDITION, LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.admin import CustomUserChangeForm, UserAdmin

User = get_user_model()


class CustomUserModelTests(TestCase):
    """Verify User creation, normalization, password hashing, UUID PK, and constraints."""

    def test_auth_user_model_is_accounts_user(self):
        self.assertEqual(User._meta.label, "accounts.User")
        self.assertEqual(User._meta.db_table, "accounts_user")
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertEqual(User.EMAIL_FIELD, "email")

    def test_create_user_generates_uuid_and_hashes_password(self):
        raw_password = "StrongTestPassword!2026"
        user = User.objects.create_user(
            email="Alice.Smith@Example.COM ",
            password=raw_password,
            first_name="Alice",
            last_name="Smith",
        )

        self.assertIsInstance(user.id, uuid.UUID)
        self.assertEqual(user.id.version, 4)
        self.assertEqual(user.email, "alice.smith@example.com")
        self.assertEqual(user.first_name, "Alice")
        self.assertEqual(user.last_name, "Smith")
        self.assertEqual(user.get_full_name(), "Alice Smith")
        self.assertEqual(user.get_short_name(), "Alice")
        self.assertEqual(str(user), "alice.smith@example.com")

        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

        # Password must never be stored in plaintext and uses Argon2id primary hasher
        self.assertNotEqual(user.password, raw_password)
        self.assertTrue(user.password.startswith("argon2$"))
        self.assertTrue(user.check_password(raw_password))
        self.assertFalse(user.check_password("WrongPassword!2026"))

        # Timestamps must be timezone-aware
        self.assertTrue(timezone.is_aware(user.date_joined))
        self.assertTrue(timezone.is_aware(user.created_at))
        self.assertTrue(timezone.is_aware(user.updated_at))

    def test_create_user_without_password_sets_unusable_password(self):
        user = User.objects.create_user(email="nopass@example.com")
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.check_password(""))

    def test_email_normalization_on_direct_save_and_clean(self):
        user = User(email="  Mixed.Case@Domain.ORG  ", first_name=" Jane ", last_name=" Doe ")
        user.set_password("StrongTestPassword!2026")
        user.full_clean()
        user.save()

        user.refresh_from_db()
        self.assertEqual(user.email, "mixed.case@domain.org")
        self.assertEqual(user.first_name, "Jane")
        self.assertEqual(user.last_name, "Doe")

    def test_duplicate_email_case_insensitive_rejected(self):
        User.objects.create_user(email="duplicate@example.com", password="StrongTestPassword!2026")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="DUPLICATE@Example.COM",
                    password="AnotherPassword!2026",
                )

    def test_db_check_constraint_rejects_empty_email(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.bulk_create([User(email="", password="!")])

    def test_create_user_requires_valid_email(self):
        for bad_email in ["", "   ", "not-an-email", "@missinglocal.com", "missingdomain@", None]:
            with self.assertRaises(ValueError):
                User.objects.create_user(email=bad_email, password="StrongTestPassword!2026")

    def test_create_user_rejects_privileged_flags(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="stafftry@example.com",
                password="StrongTestPassword!2026",
                is_staff=True,
            )
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="supertry@example.com",
                password="StrongTestPassword!2026",
                is_superuser=True,
            )

    def test_create_superuser_success_and_guardrails(self):
        admin_user = User.objects.create_superuser(
            email="Admin@MailGenius.Example",
            password="SuperStrongAdminPassword!2026",
        )
        self.assertEqual(admin_user.email, "admin@mailgenius.example")
        self.assertTrue(admin_user.is_active)
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.check_password("SuperStrongAdminPassword!2026"))

        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="bad1@example.com",
                password="SuperStrongAdminPassword!2026",
                is_staff=False,
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="bad2@example.com",
                password="SuperStrongAdminPassword!2026",
                is_superuser=False,
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(email="bad3@example.com", password="")

    def test_updated_at_advances_on_save(self):
        user = User.objects.create_user(email="ts@example.com", password="StrongTestPassword!2026")
        initial_created = user.created_at
        initial_updated = user.updated_at

        user.first_name = "Updated"
        user.save(update_fields=["first_name", "updated_at"])
        user.refresh_from_db()

        self.assertEqual(user.created_at, initial_created)
        self.assertGreaterEqual(user.updated_at, initial_updated)

    def test_crlf_rejected_in_user_fields(self):
        user = User(email="safe@example.com", first_name="Bad\r\nHeader")
        user.set_password("StrongTestPassword!2026")
        with self.assertRaises(ValidationError):
            user.full_clean()

    def test_foreign_key_and_m2m_integrity_with_auth_user_model(self):
        user = User.objects.create_user(email="fk@example.com", password="StrongTestPassword!2026")
        group = Group.objects.create(name="BetaReviewers")
        user.groups.add(group)
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["BetaReviewers"])

        ct = ContentType.objects.get_for_model(User)
        entry = LogEntry.objects.create(
            user=user,
            content_type=ct,
            object_id=str(user.pk),
            object_repr=str(user),
            action_flag=ADDITION,
            change_message="Initial check",
        )
        self.assertEqual(entry.user_id, user.id)


class UserAdminConfigurationTests(TestCase):
    """Verify Django Admin registers accounts.User safely without plaintext password exposure."""

    def test_user_registered_with_custom_admin(self):
        self.assertIn(User, admin.site._registry)
        self.assertIsInstance(admin.site._registry[User], UserAdmin)

    def test_change_form_uses_readonly_password_hash_field(self):
        form = CustomUserChangeForm()
        self.assertIsInstance(form.fields["password"], ReadOnlyPasswordHashField)

    def test_admin_search_and_readonly_fields(self):
        model_admin = admin.site._registry[User]
        self.assertIn("email", model_admin.search_fields)
        self.assertIn("id", model_admin.readonly_fields)
        self.assertIn("created_at", model_admin.readonly_fields)
        self.assertIn("updated_at", model_admin.readonly_fields)
