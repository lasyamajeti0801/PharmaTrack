"""Authentication and account lifecycle views for PharmaTrack."""

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils.decorators import method_decorator
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from apps.core.exceptions import pharmatrack_exception_handler
from apps.core.responses import success_response
from apps.core.throttles import AuthEndpointThrottle

from .audit import record_audit_event
from .models import AuditEventChoices, AuditLog, RoleChoices, User
from .permissions import IsSuperAdmin, require_roles
from .rbac import ROLE_MATRIX
from .serializers import (
    ActivateAccountSerializer,
    AdminUserSerializer,
    AuditLogSerializer,
    ChangePasswordSerializer,
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PharmaTrackTokenObtainPairSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSummarySerializer,
)


@extend_schema(tags=["Authentication"])
@method_decorator(transaction.non_atomic_requests, name="dispatch")
class PharmaTrackTokenObtainPairView(TokenObtainPairView):
    """Obtain JWT access and refresh token pair and record login audit trail."""

    serializer_class = PharmaTrackTokenObtainPairSerializer
    throttle_classes = [AuthEndpointThrottle]

    def post(self, request: Request, *args: object, **kwargs: object) -> Response:
        email = str(request.data.get("email", "")).strip().lower()
        try:
            response = super().post(request, *args, **kwargs)
        except Exception as exc:
            record_audit_event(
                request=request,
                event_type=AuditEventChoices.LOGIN_FAILED,
                actor_email=email,
                success=False,
            )
            handled = pharmatrack_exception_handler(exc, {"view": self, "request": request})
            if handled is not None:
                return handled
            raise
        actor = User.objects.filter(email=email).first()
        record_audit_event(
            request=request,
            event_type=AuditEventChoices.LOGIN_SUCCESS,
            actor=actor,
            actor_email=email,
            success=True,
        )
        return response


@extend_schema(tags=["Authentication"])
class PharmaTrackTokenRefreshView(TokenRefreshView):
    """Rotate refresh token and issue a fresh access token."""


@extend_schema(tags=["Authentication"])
class PharmaTrackTokenVerifyView(TokenVerifyView):
    """Verify validity of an issued JWT token."""


@extend_schema(tags=["Authentication"], request=RegisterSerializer)
class RegisterView(APIView):
    """Register a new PharmaTrack user account and send an activation link."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthEndpointThrottle]

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        send_mail(
            subject="Activate your PharmaTrack account",
            message=(
                f"Welcome to PharmaTrack, {user.full_name}.\n"
                f"Activate your account using uid={uid} and token={token}."
            ),
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@pharmatrack.local"),
            recipient_list=[user.email],
            fail_silently=True,
        )

        return success_response(
            data={"user": UserSummarySerializer(user).data},
            message="Account created. Check your email to activate your account.",
            status_code=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["Authentication"], request=ActivateAccountSerializer)
class ActivateAccountView(APIView):
    """Activate a newly registered user account using uid and token."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthEndpointThrottle]

    def post(self, request: Request) -> Response:
        serializer = ActivateAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uid = serializer.validated_data["uid"]
        token = serializer.validated_data["token"]

        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return Response(
                {
                    "success": False,
                    "error": {"code": "invalid_activation", "message": "Invalid activation link."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.is_active and user.is_verified:
            return success_response(
                data={"user": UserSummarySerializer(user).data},
                message="Account is already active.",
            )

        if not default_token_generator.check_token(user, token):
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_token",
                        "message": "Activation token is invalid or expired.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_active = True
        user.is_verified = True
        user.save(update_fields=["is_active", "is_verified", "updated_at"])

        return success_response(
            data={"user": UserSummarySerializer(user).data},
            message="Account activated successfully.",
        )


@extend_schema(tags=["Authentication"], request=LogoutSerializer)
class LogoutView(APIView):
    """Revoke refresh token on explicit user logout."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refresh_token = serializer.validated_data["refresh"]

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except TokenError:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_token",
                        "message": "Refresh token is invalid or already revoked.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        record_audit_event(
            request=request,
            event_type=AuditEventChoices.LOGOUT,
            actor=request.user,
            success=True,
        )
        return success_response(message="Logged out successfully.")


@extend_schema(tags=["RBAC"])
class MyPermissionsView(APIView):
    """Return the authenticated user's role and effective permissions."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        user = request.user
        display_name, perms = ROLE_MATRIX.get(user.role, (user.role, []))
        return success_response(
            data={
                "role": user.role,
                "role_display": display_name,
                "permissions": perms,
            }
        )


@extend_schema(tags=["Authentication"], request=PasswordResetRequestSerializer)
class PasswordResetRequestView(APIView):
    """Issue a password reset token email without leaking account existence."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthEndpointThrottle]

    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()

        user = User.objects.filter(email=email, is_active=True).first()
        if user is not None:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            send_mail(
                subject="PharmaTrack Password Reset",
                message=(
                    f"Reset your PharmaTrack password using uid={uid} and token={token}."
                ),
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@pharmatrack.local"),
                recipient_list=[user.email],
                fail_silently=True,
            )

        return success_response(
            message="If an active account exists for that email, reset instructions were sent."
        )


@extend_schema(tags=["Authentication"], request=PasswordResetConfirmSerializer)
class PasswordResetConfirmView(APIView):
    """Confirm password reset token and update the user's password."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthEndpointThrottle]

    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uid = serializer.validated_data["uid"]
        token = serializer.validated_data["token"]
        new_password = serializer.validated_data["new_password"]

        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return Response(
                {
                    "success": False,
                    "error": {"code": "invalid_reset", "message": "Invalid password reset link."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not default_token_generator.check_token(user, token):
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_token",
                        "message": "Password reset token is invalid or expired.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])
        return success_response(message="Password has been reset successfully.")


@extend_schema(tags=["Profile"], request=ProfileUpdateSerializer)
class UserProfileView(APIView):
    """Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return success_response(data={"user": UserSummarySerializer(request.user).data})

    def patch(self, request: Request) -> Response:
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(
            data={"user": UserSummarySerializer(request.user).data},
            message="Profile updated successfully.",
        )


@extend_schema(tags=["Profile"], request=ChangePasswordSerializer)
class ChangePasswordView(APIView):
    """Allow an authenticated user to rotate their password."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password", "updated_at"])
        return success_response(message="Password updated successfully.")


@extend_schema(tags=["User Management"])
class AdminUserViewSet(viewsets.ModelViewSet):
    """Super Admin CRUD and status management for PharmaTrack user accounts."""

    queryset = User.objects.all().order_by("-created_at")
    serializer_class = AdminUserSerializer
    permission_classes = [IsSuperAdmin]
    filterset_fields = ["role", "is_active", "is_verified"]
    search_fields = ["email", "first_name", "last_name", "department"]
    ordering_fields = ["created_at", "email", "role"]

    @action(detail=True, methods=["post"])
    def toggle_active(self, request: Request, pk: str | None = None) -> Response:
        target = self.get_object()
        if target.pk == request.user.pk and target.is_active:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "self_deactivation_blocked",
                        "message": "Administrators cannot deactivate their own account.",
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        target.is_active = not target.is_active
        target.save(update_fields=["is_active", "updated_at"])
        record_audit_event(
            request=request,
            event_type=AuditEventChoices.USER_STATUS_TOGGLED,
            actor=request.user,
            metadata={"target_user": target.email, "is_active": target.is_active},
        )
        return success_response(
            data=AdminUserSerializer(target).data,
            message=f"User {'activated' if target.is_active else 'deactivated'}.",
        )


@extend_schema(tags=["Audit"])
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only audit log feed for Super Admins and Auditors."""

    queryset = AuditLog.objects.select_related("actor").all()
    serializer_class = AuditLogSerializer
    permission_classes = [require_roles(RoleChoices.SUPER_ADMIN, RoleChoices.AUDITOR)]
    filterset_fields = ["event_type", "success"]
    search_fields = ["actor_email", "ip_address", "user_agent"]
    ordering_fields = ["created_at", "event_type"]
