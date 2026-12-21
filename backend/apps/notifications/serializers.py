"""Serializers for centralized notification center."""

from __future__ import annotations

from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for role-scoped operational notifications."""

    class Meta:
        model = Notification
        fields = (
            "id",
            "recipient",
            "target_role",
            "category",
            "severity",
            "title",
            "message",
            "reference_key",
            "is_read",
            "metadata",
            "created_at",
        )
        read_only_fields = (
            "id",
            "recipient",
            "target_role",
            "category",
            "severity",
            "title",
            "message",
            "reference_key",
            "metadata",
            "created_at",
        )
