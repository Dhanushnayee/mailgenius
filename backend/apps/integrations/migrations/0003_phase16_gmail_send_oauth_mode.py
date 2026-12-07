"""Additive migration adding authorize_gmail_send mode and return_draft_id to GoogleOAuthState."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("integrations", "0002_phase15_gmail_incremental_mode"),
    ]

    operations = [
        migrations.AlterField(
            model_name="googleoauthstate",
            name="action_mode",
            field=models.CharField(
                choices=[
                    ("connect", "Connect"),
                    ("reauthorize", "Reauthorize"),
                    ("switch", "Switch Account"),
                    ("authorize_gmail", "Authorize Gmail Read-Only"),
                    ("authorize_gmail_send", "Authorize Gmail Send"),
                ],
                default="connect",
                max_length=32,
                verbose_name="OAuth flow mode",
            ),
        ),
        migrations.AddField(
            model_name="googleoauthstate",
            name="return_draft_id",
            field=models.UUIDField(
                blank=True,
                help_text="Preserved non-sensitive local draft UUID so Compose reopens the pending email after incremental Gmail send authorization.",
                null=True,
                verbose_name="optional compose draft UUID",
            ),
        ),
    ]
