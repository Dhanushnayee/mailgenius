"""URL routing for /api/v1/auth/ authentication endpoints."""

from django.urls import path

from apps.accounts.profile_views import ChangePasswordView
from apps.accounts.views import (
    CSRFTokenView,
    CurrentUserView,
    DemoAuthConfigView,
    DemoLoginView,
    LoginView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RefreshTokenView,
    RegisterView,
    ResendOTPView,
    VerifyEmailOTPView,
)

app_name = "accounts_auth"

urlpatterns = [
    path("csrf/", CSRFTokenView.as_view(), name="csrf"),
    path("demo-config/", DemoAuthConfigView.as_view(), name="demo-config"),
    path("demo-login/", DemoLoginView.as_view(), name="demo-login"),
    path("register/", RegisterView.as_view(), name="register"),
    path("verify-email/", VerifyEmailOTPView.as_view(), name="verify-email"),
    path("resend-otp/", ResendOTPView.as_view(), name="resend-otp"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("refresh/", RefreshTokenView.as_view(), name="refresh"),
    path("me/", CurrentUserView.as_view(), name="me"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path(
        "password-reset/request/",
        PasswordResetRequestView.as_view(),
        name="password-reset-request",
    ),
    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
]

