"""Base abstract models shared across PharmaTrack domain apps."""

import uuid

from django.db import models


class TimeStampedModel(models.Model):
    """Abstract base model providing created_at and updated_at audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class UUIDTimeStampedModel(TimeStampedModel):
    """Abstract base model using a UUID primary key with audit timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta(TimeStampedModel.Meta):
        abstract = True
