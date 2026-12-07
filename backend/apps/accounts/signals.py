"""Signals ensuring every User gets companion UserProfile and UserPreferences rows."""

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.profile_models import UserPreferences, UserProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_user_profile_and_preferences(sender, instance, created, raw=False, **kwargs):
    """Automatically initialize default profile and preferences for newly created users."""
    if raw or not created:
        return
    UserProfile.objects.get_or_create(user=instance)
    UserPreferences.objects.get_or_create(user=instance)
