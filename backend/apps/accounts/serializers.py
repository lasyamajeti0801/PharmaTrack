"""Serializers for PharmaTrack authentication and account workflows."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.core.validators import validate_no_html_tags

from .models import AuditLog, RoleChoices, User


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


class RegisterSerializer(serializers.ModelSerializer):
    """Validate self-service user registration without privilege escalation."""

    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = (
            "email",
            "password",
            "password_confirm",
            "first_name",
            "last_name",
            "role",
            "phone",
            "department",
        )

    def validate_role(self, value: str) -> str:
        if value == RoleChoices.SUPER_ADMIN:
            raise serializers.ValidationError("Self-registration as Super Admin is not permitted.")
        return value

    def validate_first_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_last_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_department(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data: dict[str, Any]) -> User:
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        return User.objects.create_user(
            password=password,
            is_active=False,
            is_verified=False,
            **validated_data,
        )


class ActivateAccountSerializer(serializers.Serializer):
    """Validate base64 uid and cryptographic activation token."""

    uid = serializers.CharField()
    token = serializers.CharField()


class LogoutSerializer(serializers.Serializer):
    """Validate refresh token to revoke on logout."""

    refresh = serializers.CharField()


class PasswordResetRequestSerializer(serializers.Serializer):
    """Validate email input for requesting a password reset."""

    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Validate uid, reset token, and matching strong replacement password."""

    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Passwords do not match."})
        validate_password(attrs["new_password"])
        return attrs


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Allow authenticated users to update safe personal profile attributes."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "phone", "department")


class ChangePasswordSerializer(serializers.Serializer):
    """Validate current password and new replacement password."""

    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        user: User = self.context["request"].user
        if not user.check_password(attrs["current_password"]):
            raise serializers.ValidationError(
                {"current_password": "Current password is incorrect."}
            )
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password_confirm": "Passwords do not match."})
        validate_password(attrs["new_password"], user=user)
        return attrs


class AdminUserSerializer(serializers.ModelSerializer):
    """Full user serializer for Super Admin user administration."""

    full_name = serializers.ReadOnlyField()
    password = serializers.CharField(write_only=True, required=False, min_length=8)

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
            "is_active",
            "is_verified",
            "password",
            "created_at",
            "last_login",
        )
        read_only_fields = ("id", "created_at", "last_login")

    def create(self, validated_data: dict[str, Any]) -> User:
        password = validated_data.pop("password", None)
        if not password:
            raise serializers.ValidationError(
                {"password": "Password is required when creating a user."}
            )
        validate_password(password)
        return User.objects.create_user(password=password, **validated_data)

    def update(self, instance: User, validated_data: dict[str, Any]) -> User:
        password = validated_data.pop("password", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            validate_password(password, user=instance)
            instance.set_password(password)
        instance.save()
        return instance


class AuditLogSerializer(serializers.ModelSerializer):
    """Read-only serializer for authentication and security audit logs."""

    class Meta:
        model = AuditLog
        fields = (
            "id",
            "actor",
            "actor_email",
            "event_type",
            "success",
            "ip_address",
            "user_agent",
            "metadata",
            "created_at",
        )
        read_only_fields = fields
