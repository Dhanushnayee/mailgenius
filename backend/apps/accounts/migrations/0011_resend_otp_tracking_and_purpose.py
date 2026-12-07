"""Additive migration for OTP purpose isolation and Resend email ID tracking."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0010_phase19_analytics_admin_billing_notifications"),
    ]

    operations = [
        migrations.AddField(
            model_name="emailverificationotp",
            name="purpose",
            field=models.CharField(
                db_index=True,
                default="email_verification_otp",
                help_text="Explicit verification purpose isolating registration OTPs from other workflows.",
                max_length=64,
                verbose_name="OTP purpose",
            ),
        ),
        migrations.AddField(
            model_name="emailverificationotp",
            name="delivery_provider",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Transactional email provider that accepted the OTP message (e.g., resend).",
                max_length=32,
                verbose_name="delivery provider",
            ),
        ),
        migrations.AddField(
            model_name="emailverificationotp",
            name="provider_message_id",
            field=models.CharField(
                blank=True,
                db_index=True,
                default="",
                help_text="Provider tracking ID (e.g., Resend email ID) stored without the OTP value.",
                max_length=128,
                verbose_name="provider message ID",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="emailverificationotp",
            name="uq_accounts_single_active_email_otp",
        ),
        migrations.AddConstraint(
            model_name="emailverificationotp",
            constraint=models.UniqueConstraint(
                condition=models.Q(("consumed_at__isnull", True), ("invalidated_at__isnull", True)),
                fields=("user", "purpose"),
                name="uq_accounts_single_active_email_otp",
            ),
        ),
        migrations.AddIndex(
            model_name="emailverificationotp",
            index=models.Index(
                fields=["user", "purpose", "-created_at"],
                name="idx_email_otp_user_purpose",
            ),
        ),
        migrations.AddField(
            model_name="passwordresettoken",
            name="delivery_provider",
            field=models.CharField(
                blank=True,
                default="",
                max_length=32,
                verbose_name="delivery provider",
            ),
        ),
        migrations.AddField(
            model_name="passwordresettoken",
            name="provider_message_id",
            field=models.CharField(
                blank=True,
                db_index=True,
                default="",
                max_length=128,
                verbose_name="provider message ID",
            ),
        ),
        migrations.AddField(
            model_name="emailchangerequest",
            name="delivery_provider",
            field=models.CharField(
                blank=True,
                default="",
                max_length=32,
                verbose_name="delivery provider",
            ),
        ),
        migrations.AddField(
            model_name="emailchangerequest",
            name="provider_message_id",
            field=models.CharField(
                blank=True,
                db_index=True,
                default="",
                max_length=128,
                verbose_name="provider message ID",
            ),
        ),
    ]
