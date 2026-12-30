"""Reusable abstract Django model foundations for MailGenius AI."""

import uuid

from django.db import models


class UUIDModel(models.Model):
    """Provides a non-sequential UUIDv4 primary key."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    """Provides timezone-aware creation and last-modification timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class BaseModel(UUIDModel, TimeStampedModel):
    """Standard abstract base combining UUID primary key and audit timestamps."""

    class Meta:
        abstract = True
