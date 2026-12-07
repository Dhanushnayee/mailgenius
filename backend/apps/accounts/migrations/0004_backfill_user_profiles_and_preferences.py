"""Data migration backfilling UserProfile & UserPreferences for any pre-existing users."""

from django.db import migrations


def backfill_profiles_and_preferences(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    UserProfile = apps.get_model("accounts", "UserProfile")
    UserPreferences = apps.get_model("accounts", "UserPreferences")

    existing_profile_ids = set(UserProfile.objects.values_list("user_id", flat=True))
    existing_pref_ids = set(UserPreferences.objects.values_list("user_id", flat=True))

    profiles_to_create = []
    prefs_to_create = []

    for user in User.objects.all().iterator():
        if user.id not in existing_profile_ids:
            profiles_to_create.append(UserProfile(user_id=user.id))
        if user.id not in existing_pref_ids:
            prefs_to_create.append(UserPreferences(user_id=user.id))
        if user.is_superuser and user.role != "admin":
            User.objects.filter(pk=user.pk).update(role="admin")

    if profiles_to_create:
        UserProfile.objects.bulk_create(profiles_to_create, ignore_conflicts=True)
    if prefs_to_create:
        UserPreferences.objects.bulk_create(prefs_to_create, ignore_conflicts=True)


def noop_reverse(apps, schema_editor):
    """Reverse migration intentionally preserves existing user profiles and preferences."""


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_phase6_profile_preferences_and_account"),
    ]

    operations = [
        migrations.RunPython(backfill_profiles_and_preferences, reverse_code=noop_reverse),
    ]
