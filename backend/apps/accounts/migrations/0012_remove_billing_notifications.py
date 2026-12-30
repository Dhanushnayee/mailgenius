"""Remove paid billing notification preference field from UserPreferences."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0011_resend_otp_tracking_and_purpose"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        'ALTER TABLE "accounts_user_preferences" '
                        'DROP COLUMN IF EXISTS "billing_notifications" CASCADE;'
                    ),
                    reverse_sql=migrations.RunSQL.noop,
                ),
            ],
            state_operations=[
                migrations.RemoveField(
                    model_name="userpreferences",
                    name="billing_notifications",
                ),
            ],
        ),
    ]
