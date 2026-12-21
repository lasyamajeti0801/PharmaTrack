"""Serializers for PharmaTrack authentication and account workflows."""

from __future__ import annotations

from typing import Any

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class UserSummarySerializer(serializers.ModelSerializer):
    """Lightweight serialized representation of an authenticated PharmaTrack user."""

    full_name = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "phone",
            "department",
            "is_verified",
            "is_active",
        )
        read_only_fields = ("id", "email", "role", "is_verified", "is_active")


class PharmaTrackTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Issue JWT access/refresh tokens enriched with role and user metadata."""

    @classmethod
    def get_token(cls, user: User) -> Any:
        token = super().get_token(user)
        token["email"] = user.email
        token["role"] = user.role
        token["full_name"] = user.full_name
        token["is_verified"] = user.is_verified
        return token

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        data = super().validate(attrs)
        data["user"] = UserSummarySerializer(self.user).data
        return data
