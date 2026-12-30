"""Additive migration updating AccountAuditLog.action choices for Phase 17 events."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0007_phase16_gmail_send_audit_actions"),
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
                    ("gmail_scope_authorized", "Gmail read-only scope authorized"),
                    ("gmail_sync_started", "Gmail sync started"),
                    ("gmail_sync_completed", "Gmail sync completed"),
                    ("gmail_sync_failed", "Gmail sync failed"),
                    ("gmail_sync_paused", "Gmail sync paused"),
                    ("gmail_sync_resumed", "Gmail sync resumed"),
                    ("gmail_send_scope_authorized", "Gmail send scope authorized"),
                    ("gmail_send_requested", "Gmail send requested"),
                    ("gmail_send_accepted", "Gmail send accepted by provider"),
                    ("gmail_send_failed", "Gmail send failed"),
                    ("gmail_send_uncertain", "Gmail send outcome uncertain"),
                    ("gmail_send_reconciled", "Gmail send status reconciled"),
                    ("gmail_attachment_uploaded", "Gmail outgoing attachment uploaded"),
                    ("gmail_attachment_deleted", "Gmail outgoing attachment deleted"),
                    ("resume_uploaded", "Resume uploaded"),
                    ("resume_parsed", "Resume structured profile parsed"),
                    ("resume_updated", "Resume updated"),
                    ("resume_analyzed", "Resume quality and ATS estimate analyzed"),
                    ("resume_matched_job", "Resume matched against job description"),
                    ("resume_improved", "Resume improvement suggestions generated"),
                    ("resume_deleted", "Resume deleted"),
                    ("document_uploaded", "AI document uploaded"),
                    ("document_updated", "AI document metadata updated"),
                    ("document_summarized", "AI document summarized"),
                    ("document_question_asked", "AI document question asked"),
                    ("document_extracted", "AI document structured data extracted"),
                    ("document_compared", "AI documents compared"),
                    ("document_deleted", "AI document deleted"),
                    ("voice_transcribed", "Voice audio transcribed"),
                    ("voice_email_generated", "Email generated from voice transcript"),
                ],
                db_index=True,
                max_length=64,
                verbose_name="audit action",
            ),
        ),
    ]
