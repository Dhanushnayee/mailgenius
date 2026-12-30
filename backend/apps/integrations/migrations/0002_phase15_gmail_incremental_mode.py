"""Additive migration adding authorize_gmail action_mode choice to GoogleOAuthState."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("integrations", "0001_initial"),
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
                ],
                default="connect",
                max_length=24,
                verbose_name="OAuth flow mode",
            ),
        ),
    ]
