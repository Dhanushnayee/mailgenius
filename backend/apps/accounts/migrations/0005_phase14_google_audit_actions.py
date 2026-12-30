"""Additive migration updating AccountAuditLog.action choices for Phase 14 Google OAuth events."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_backfill_user_profiles_and_preferences"),
    ]

    operations = [
        migrations.AlterField(
            model_name="accountauditlog",
            name="action",
            field=models.CharField(
                choices=[
                    ("profile_updated", "Profile updated"),
                    ("avatar_uploaded", "Avatar uploaded"),
                    ("avatar_removed", "Avatar removed"),
                    ("onboarding_updated", "Onboarding progress saved"),
                    ("onboarding_completed", "Onboarding completed"),
                    ("onboarding_restarted", "Onboarding restarted"),
                    ("preferences_updated", "Preferences updated"),
                    ("password_changed", "Password changed"),
                    ("email_change_requested", "Email change requested"),
                    ("email_change_confirmed", "Email change confirmed"),
                    ("data_exported", "Personal data exported"),
                    ("account_deletion_requested", "Account deletion requested"),
                    ("account_deletion_confirmed", "Account deletion confirmed"),
                    ("google_account_connected", "Google account connected"),
                    ("google_account_reauthorized", "Google account reauthorized"),
                    ("google_account_verified", "Google account connection verified"),
                    ("google_account_disconnected", "Google account disconnected"),
                    ("google_oauth_failed", "Google OAuth attempt failed"),
                ],
                db_index=True,
                max_length=64,
                verbose_name="audit action",
            ),
        ),
    ]
