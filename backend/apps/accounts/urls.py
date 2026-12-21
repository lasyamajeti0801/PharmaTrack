"""URL routes for authentication and user accounts."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ActivateAccountView,
    AdminUserViewSet,
    AuditLogViewSet,
    ChangePasswordView,
    LogoutView,
    MyPermissionsView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    PharmaTrackTokenObtainPairView,
    PharmaTrackTokenRefreshView,
    PharmaTrackTokenVerifyView,
    RegisterView,
    UserProfileView,
)

app_name = "accounts"

router = DefaultRouter()
router.register("users", AdminUserViewSet, basename="admin-users")
router.register("audit-logs", AuditLogViewSet, basename="audit-logs")

urlpatterns = [
    path("", include(router.urls)),
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/activate/", ActivateAccountView.as_view(), name="activate"),
    path("auth/login/", PharmaTrackTokenObtainPairView.as_view(), name="login"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("auth/me/", UserProfileView.as_view(), name="user-profile"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("auth/password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path(
        "auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path("auth/permissions/", MyPermissionsView.as_view(), name="my-permissions"),
    path("auth/token/", PharmaTrackTokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("auth/token/refresh/", PharmaTrackTokenRefreshView.as_view(), name="token-refresh"),
    path("auth/token/verify/", PharmaTrackTokenVerifyView.as_view(), name="token-verify"),
]
