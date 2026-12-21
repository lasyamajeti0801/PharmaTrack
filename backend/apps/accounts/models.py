"""Custom User, Role, and Permission models for PharmaTrack."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models

from apps.core.models import UUIDTimeStampedModel


class RoleChoices(models.TextChoices):
    """Canonical enterprise roles in PharmaTrack."""

    SUPER_ADMIN = "super_admin", "Super Admin"
    PHARMACIST = "pharmacist", "Pharmacist"
    WAREHOUSE_MANAGER = "warehouse_manager", "Warehouse Manager"
    SUPPLIER = "supplier", "Supplier"
    DISTRIBUTOR = "distributor", "Distributor"
    FINANCE_MANAGER = "finance_manager", "Finance Manager"
    QC_OFFICER = "qc_officer", "Quality Control Officer"
    AUDITOR = "auditor", "Auditor"


class Permission(UUIDTimeStampedModel):
    """Granular domain permission assignable to PharmaTrack roles."""

    code = models.CharField(max_length=100, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    module = models.CharField(max_length=60, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["module", "code"]

    def __str__(self) -> str:
        return f"{self.code} ({self.module})"


class Role(UUIDTimeStampedModel):
    """Normalized role catalog linked to granular permissions."""

    slug = models.CharField(
        max_length=32,
        choices=RoleChoices.choices,
        unique=True,
        db_index=True,
    )
    display_name = models.CharField(max_length=80)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(Permission, related_name="roles", blank=True)

    class Meta:
        ordering = ["slug"]

    def __str__(self) -> str:
        return self.display_name


class UserManager(BaseUserManager["User"]):
    """Custom manager using email as the unique login identifier."""

    use_in_migrations = True

    def _create_user(
        self,
        email: str,
        password: str | None,
        **extra_fields: Any,
    ) -> User:
        if not email:
            raise ValueError("The email address must be provided.")
        normalized_email = self.normalize_email(email).lower()
        extra_fields.setdefault("username", normalized_email)
        user = self.model(email=normalized_email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> User:
        """Create and persist a standard PharmaTrack user."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("role", RoleChoices.PHARMACIST)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(
        self,
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> User:
        """Create and persist a Super Admin user."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_verified", True)
        extra_fields.setdefault("role", RoleChoices.SUPER_ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser, UUIDTimeStampedModel):
    """Custom PharmaTrack user with UUID PK, email login, and enterprise role."""

    username = models.CharField(max_length=150, blank=True)
    email = models.EmailField(unique=True, db_index=True)
    role = models.CharField(
        max_length=32,
        choices=RoleChoices.choices,
        default=RoleChoices.PHARMACIST,
        db_index=True,
    )
    role_profile = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    phone = models.CharField(max_length=30, blank=True)
    department = models.CharField(max_length=100, blank=True)
    is_verified = models.BooleanField(default=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()  # type: ignore[assignment]

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    @property
    def full_name(self) -> str:
        """Return formatted full name or email fallback."""
        combined = f"{self.first_name} {self.last_name}".strip()
        return combined or self.email

    def __str__(self) -> str:
        return f"{self.email} [{self.role}]"


class AuditEventChoices(models.TextChoices):
    """Canonical authentication and access audit event types."""

    LOGIN_SUCCESS = "login_success", "Login Success"
    LOGIN_FAILED = "login_failed", "Login Failed"
    LOGOUT = "logout", "Logout"
    REGISTER = "register", "User Registration"
    ACTIVATE = "activate", "Account Activation"
    PASSWORD_RESET_REQUEST = "password_reset_request", "Password Reset Request"
    PASSWORD_RESET_CONFIRM = "password_reset_confirm", "Password Reset Confirm"
    PASSWORD_CHANGE = "password_change", "Password Change"
    USER_STATUS_TOGGLED = "user_status_toggled", "User Status Toggled"


class AuditLog(UUIDTimeStampedModel):
    """Immutable audit log of security and authentication events."""

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor_email = models.EmailField(blank=True, db_index=True)
    event_type = models.CharField(
        max_length=48,
        choices=AuditEventChoices.choices,
        db_index=True,
    )
    success = models.BooleanField(default=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event_type", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.event_type} ({self.actor_email or 'anonymous'})"
