"""API views for role-scoped notification inbox and read-state management."""

from __future__ import annotations

from django.db.models import Q, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.core.responses import success_response

from .models import Notification, NotificationSeverity
from .serializers import NotificationSerializer


@extend_schema(tags=["Notifications"])
class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """List, filter, count, and acknowledge role- or user-targeted notifications."""

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["category", "severity", "is_read", "target_role"]
    search_fields = ["title", "message", "reference_key"]

    def get_queryset(self) -> QuerySet[Notification]:
        if getattr(self, "swagger_fake_view", False) or not self.request.user.is_authenticated:
            return Notification.objects.none()
        user = self.request.user
        base = Notification.objects.all()
        if user.role == RoleChoices.SUPER_ADMIN:
            return base
        return base.filter(
            Q(recipient=user)
            | Q(target_role=user.role)
            | (Q(recipient__isnull=True) & Q(target_role=""))
        )

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request: Request, pk: str | None = None) -> Response:
        notification = self.get_object()
        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read", "updated_at"])
        return success_response(data=self.get_serializer(notification).data)

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request: Request) -> Response:
        updated = self.get_queryset().filter(is_read=False).update(is_read=True)
        return success_response(data={"updated_count": updated})

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request: Request) -> Response:
        qs = self.get_queryset().filter(is_read=False)
        return success_response(
            data={
                "unread_count": qs.count(),
                "critical_unread": qs.filter(severity=NotificationSeverity.CRITICAL).count(),
            }
        )
