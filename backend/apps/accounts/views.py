"""Thin DRF APIView layer for Phase 05 authentication endpoints."""

from django.conf import settings
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.accounts.authentication import CookieJWTAuthentication, enforce_csrf_for_request
from apps.accounts.permissions import IsVerifiedActiveUser
from apps.accounts.serializers import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    ResendOTPSerializer,
    StandardEnvelopeSerializer,
    UserPublicSerializer,
    VerifyEmailOTPSerializer,
)
from apps.accounts.services.auth_service import (
    AuthServiceError,
    confirm_password_reset,
    extract_client_metadata,
    login_user,
    logout_user_session,
    refresh_user_session,
    register_user,
    request_password_reset,
    resend_verification_otp,
    verify_email_otp,
)
from apps.accounts.services.token_service import clear_auth_cookies, set_auth_cookies
from apps.accounts.throttles import (
    AuthLoginThrottle,
    AuthOTPResendEmailThrottle,
    AuthOTPResendThrottle,
    AuthOTPVerifyEmailThrottle,
    AuthOTPVerifyThrottle,
    AuthPasswordResetThrottle,
    AuthRefreshThrottle,
    AuthRegisterThrottle,
)
from core.responses import error_response, success_response


def _service_error_response(exc):
    return error_response(
        message=exc.message,
        errors=exc.errors,
        status_code=exc.status_code,
        headers=exc.headers or None,
    )


def _apply_no_store_headers(response):
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response


def _has_auth_cookies(request):
    access_name = getattr(settings, "AUTH_ACCESS_COOKIE_NAME", "mg_access_token")
    refresh_name = getattr(settings, "AUTH_REFRESH_COOKIE_NAME", "mg_refresh_token")
    return bool(request.COOKIES.get(access_name) or request.COOKIES.get(refresh_name))


@method_decorator([never_cache, ensure_csrf_cookie], name="dispatch")
class CSRFTokenView(APIView):
    """Issue a CSRF cookie for SPA clients prior to unsafe cookie-backed requests."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Issue CSRF protection cookie",
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        token = get_token(request)
        response = success_response(
            data={"csrf_token": token},
            message="CSRF cookie initialized.",
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class RegisterView(APIView):
    """Register a new unverified account and dispatch a six-digit email verification OTP."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRegisterThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Register a new user account",
        request=RegisterSerializer,
        responses={
            201: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Validation error"),
            409: OpenApiResponse(description="Email already registered"),
            429: OpenApiResponse(description="Rate limit exceeded"),
            503: OpenApiResponse(description="Email delivery provider unavailable/unconfigured"),
        },
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = register_user(
                full_name=serializer.validated_data["full_name"],
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                terms_accepted=serializer.validated_data["terms_accepted"],
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        reused_existing = bool(result.get("reused_existing_account", False))
        response = success_response(
            data={
                "user": UserPublicSerializer(result["user"]).data,
                "requires_verification": True,
                "otp_expires_at": result["otp_expires_at"].isoformat(),
                "otp_expiry_minutes": result["otp_expiry_minutes"],
                "resend_cooldown_seconds": result["resend_cooldown_seconds"],
            },
            message=(
                "A fresh 6-digit verification code has been accepted for delivery—"
                "enter the latest code from your inbox to continue."
                if reused_existing
                else "Account created. Your verification email has been accepted for delivery—"
                "enter the 6-digit code from your inbox to activate your account."
            ),
            status_code=status.HTTP_200_OK if reused_existing else status.HTTP_201_CREATED,
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class VerifyEmailOTPView(APIView):
    """Verify six-digit email OTP, activate account, and issue HttpOnly JWT cookies."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthOTPVerifyThrottle, AuthOTPVerifyEmailThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Verify email address with 6-digit OTP",
        request=VerifyEmailOTPSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid or expired OTP"),
            429: OpenApiResponse(description="Attempt or rate limit exceeded"),
        },
    )
    def post(self, request):
        serializer = VerifyEmailOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = verify_email_otp(
                email=serializer.validated_data["email"],
                otp_code=serializer.validated_data["otp"],
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        if "error" in result:
            return _apply_no_store_headers(_service_error_response(result["error"]))

        get_token(request)
        response = success_response(
            data={"user": UserPublicSerializer(result["user"]).data},
            message="Email verified successfully. You are now signed in.",
            status_code=status.HTTP_200_OK,
        )
        set_auth_cookies(
            response,
            access_token=result["access_token"],
            refresh_token=result["refresh_token"],
            remember_me=result["remember_me"],
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class ResendOTPView(APIView):
    """Resend email verification OTP with cooldown and anti-enumeration response."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthOTPResendThrottle, AuthOTPResendEmailThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Resend email verification OTP",
        request=ResendOTPSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            429: OpenApiResponse(description="Cooldown or rate limit active"),
            503: OpenApiResponse(description="Email delivery provider unavailable/unconfigured"),
        },
    )
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = resend_verification_otp(
                email=serializer.validated_data["email"],
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response_data = {
            "resend_cooldown_seconds": result["resend_cooldown_seconds"],
            "otp_expiry_minutes": result["otp_expiry_minutes"],
        }
        if result.get("otp_expires_at") is not None:
            response_data["otp_expires_at"] = result["otp_expires_at"].isoformat()

        response = success_response(
            data=response_data,
            message=(
                "If an unverified account exists for this email address, "
                "a new verification code has been requested for delivery."
            ),
            status_code=status.HTTP_200_OK,
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class LoginView(APIView):
    """Authenticate email/password credentials and set HttpOnly JWT cookies."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthLoginThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Sign in with email and password",
        request=LoginSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Invalid credentials"),
            403: OpenApiResponse(description="Email not verified or account inactive"),
            429: OpenApiResponse(description="Temporarily locked or rate limited"),
        },
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = login_user(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                remember_me=serializer.validated_data["remember_me"],
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(result["user"]).data,
                "remember_me": result["remember_me"],
            },
            message="Signed in successfully.",
            status_code=status.HTTP_200_OK,
        )
        set_auth_cookies(
            response,
            access_token=result["access_token"],
            refresh_token=result["refresh_token"],
            remember_me=result["remember_me"],
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class RefreshTokenView(APIView):
    """Rotate refresh cookie token and mint fresh HttpOnly access + refresh cookies."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRefreshThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Refresh access and refresh JWT cookies",
        request=None,
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(
                description="Missing, invalid, expired, or revoked refresh cookie"
            ),
            403: OpenApiResponse(description="CSRF verification failed"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request):
        if _has_auth_cookies(request):
            enforce_csrf_for_request(request)

        refresh_name = getattr(settings, "AUTH_REFRESH_COOKIE_NAME", "mg_refresh_token")
        raw_refresh = request.COOKIES.get(refresh_name)

        try:
            result = refresh_user_session(raw_refresh_token=raw_refresh)
        except AuthServiceError as exc:
            response = _service_error_response(exc)
            clear_auth_cookies(response)
            return _apply_no_store_headers(response)

        get_token(request)
        response = success_response(
            data={"user": UserPublicSerializer(result["user"]).data},
            message="Session refreshed successfully.",
            status_code=status.HTTP_200_OK,
        )
        set_auth_cookies(
            response,
            access_token=result["access_token"],
            refresh_token=result["refresh_token"],
            remember_me=result["remember_me"],
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class LogoutView(APIView):
    """Blacklist the current refresh cookie token and clear HttpOnly auth cookies."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Sign out and revoke active refresh token",
        request=None,
        responses={
            200: StandardEnvelopeSerializer,
            403: OpenApiResponse(description="CSRF verification failed"),
        },
    )
    def post(self, request):
        if _has_auth_cookies(request):
            enforce_csrf_for_request(request)

        refresh_name = getattr(settings, "AUTH_REFRESH_COOKIE_NAME", "mg_refresh_token")
        raw_refresh = request.COOKIES.get(refresh_name)
        logout_user_session(raw_refresh_token=raw_refresh)

        response = success_response(
            data={"logged_out": True},
            message="Signed out successfully.",
            status_code=status.HTTP_200_OK,
        )
        clear_auth_cookies(response)
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class CurrentUserView(APIView):
    """Return safe profile details for the currently authenticated, verified user."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Authentication"],
        summary="Retrieve current authenticated user",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Not authenticated or expired access cookie"),
        },
    )
    def get(self, request):
        get_token(request)
        response = success_response(
            data={"user": UserPublicSerializer(request.user).data},
            message="Authenticated user retrieved.",
            status_code=status.HTTP_200_OK,
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class PasswordResetRequestView(APIView):
    """Request a password reset email with anti-enumeration generic response."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthPasswordResetThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Request a password reset email",
        request=PasswordResetRequestSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            429: OpenApiResponse(description="Rate limit exceeded"),
            503: OpenApiResponse(description="Email delivery provider unavailable/unconfigured"),
        },
    )
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = request_password_reset(
                email=serializer.validated_data["email"],
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={"cooldown_seconds": result["cooldown_seconds"]},
            message=(
                "If an active account exists for this email address, "
                "password reset instructions have been sent."
            ),
            status_code=status.HTTP_200_OK,
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class PasswordResetConfirmView(APIView):
    """Confirm password reset using a single-use token and revoke all outstanding sessions."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthPasswordResetThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Confirm password reset and set a new password",
        request=PasswordResetConfirmSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid/expired token or weak password"),
            429: OpenApiResponse(description="Attempt or rate limit exceeded"),
        },
    )
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            result = confirm_password_reset(
                email=serializer.validated_data["email"],
                token=serializer.validated_data["token"],
                new_password=serializer.validated_data["new_password"],
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        if "error" in result:
            return _apply_no_store_headers(_service_error_response(result["error"]))

        response = success_response(
            data={"password_reset": True},
            message=(
                "Your password has been updated and active sessions were signed out. "
                "Please sign in with your new password."
            ),
            status_code=status.HTTP_200_OK,
        )
        clear_auth_cookies(response)
        return _apply_no_store_headers(response)


def _resolve_demo_settings():
    """Read server-side demo login configuration supporting both Phase 08 and legacy aliases."""
    enabled = bool(
        getattr(settings, "DEMO_ACCOUNT_ENABLED", False)
        or getattr(settings, "DEMO_LOGIN_ENABLED", False)
    )
    email = (
        getattr(settings, "DEMO_USER_EMAIL", "")
        or getattr(settings, "DEMO_ACCOUNT_EMAIL", "")
        or ""
    ).strip().lower()
    password = (
        getattr(settings, "DEMO_USER_PASSWORD", "")
        or getattr(settings, "DEMO_ACCOUNT_PASSWORD", "")
        or ""
    )
    return enabled, email, password


def _resolve_demo_admin_settings():
    """Read server-side demo admin login configuration (never exposed to clients)."""
    enabled = bool(
        getattr(settings, "DEMO_ACCOUNT_ENABLED", False)
        or getattr(settings, "DEMO_LOGIN_ENABLED", False)
    )
    email = (getattr(settings, "DEMO_ADMIN_EMAIL", "") or "").strip().lower()
    password = getattr(settings, "DEMO_ADMIN_PASSWORD", "") or ""
    return enabled, email, password


@method_decorator(never_cache, name="dispatch")
class DemoAuthConfigView(APIView):
    """Return demo login availability status without ever exposing demo credentials publicly.

    Disabled by default in production (`DEMO_ACCOUNT_ENABLED=False`).
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Check whether demo login is enabled in this environment",
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        demo_enabled, demo_email, demo_password = _resolve_demo_settings()
        _, admin_email, admin_password = _resolve_demo_admin_settings()

        user_configured = bool(demo_email and demo_password)
        admin_configured = bool(admin_email and admin_password)

        if not demo_enabled or (not user_configured and not admin_configured):
            return _apply_no_store_headers(
                success_response(
                    data={
                        "enabled": False,
                        "account_ready": False,
                        "admin_enabled": False,
                        "admin_account_ready": False,
                    },
                    message="Demo login is not enabled in this environment.",
                    status_code=status.HTTP_200_OK,
                )
            )

        from django.contrib.auth import get_user_model
        from django.db.models import Q
        from apps.accounts.constants import UserRole

        user_model = get_user_model()
        account_ready = (
            user_model.objects.filter(
                email=demo_email,
                is_active=True,
                is_email_verified=True,
            ).exists()
            if user_configured
            else False
        )
        admin_account_ready = (
            user_model.objects.filter(
                email=admin_email,
                is_active=True,
                is_email_verified=True,
            )
            .filter(Q(role=UserRole.ADMIN.value) | Q(is_staff=True) | Q(is_superuser=True))
            .exists()
            if admin_configured
            else False
        )

        return _apply_no_store_headers(
            success_response(
                data={
                    "enabled": True,
                    "account_ready": account_ready,
                    "admin_enabled": admin_configured,
                    "admin_account_ready": admin_account_ready,
                },
                message="Demo login availability retrieved.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class DemoLoginView(APIView):
    """Authenticate the controlled demo user or demo admin account server-side via the real login pipeline.

    Security guarantees:
    - Strictly disabled when DEMO_ACCOUNT_ENABLED is False (default in production)
    - Never exposes demo credentials to the frontend or public APIs
    - Authenticates via real login_user() (Argon2id hash verification + verification check)
    - Verifies admin role/staff privilege when account_type='admin'
    - Issues standard HttpOnly JWT access and refresh cookies via set_auth_cookies()
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthLoginThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Sign in using the environment-configured demo user or demo admin account",
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid demo account_type"),
            403: OpenApiResponse(description="Demo login is disabled in this environment"),
            503: OpenApiResponse(description="Demo account is not seeded or configured"),
        },
    )
    def post(self, request):
        raw_account_type = (
            request.data.get("account_type", "user")
            if isinstance(request.data, dict)
            else "user"
        )
        account_type = str(raw_account_type or "user").strip().lower()
        if account_type not in {"user", "admin"}:
            return _apply_no_store_headers(
                error_response(
                    message="Invalid demo account type. Expected 'user' or 'admin'.",
                    errors={"account_type": ["Must be 'user' or 'admin'."]},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            )

        is_admin_demo = account_type == "admin"
        if is_admin_demo:
            demo_enabled, demo_email, demo_password = _resolve_demo_admin_settings()
        else:
            demo_enabled, demo_email, demo_password = _resolve_demo_settings()

        if not demo_enabled:
            return _apply_no_store_headers(
                error_response(
                    message="Demo account login is disabled in this environment.",
                    errors={"code": "DEMO_LOGIN_DISABLED"},
                    status_code=status.HTTP_403_FORBIDDEN,
                )
            )

        if not demo_email or not demo_password:
            env_hint = (
                "Set DEMO_ADMIN_EMAIL and DEMO_ADMIN_PASSWORD in backend/.env."
                if is_admin_demo
                else "Set DEMO_USER_EMAIL and DEMO_USER_PASSWORD in backend/.env."
            )
            return _apply_no_store_headers(
                error_response(
                    message=(
                        f"Demo {'admin ' if is_admin_demo else ''}account credentials are not configured on the server. "
                        f"{env_hint}"
                    ),
                    errors={
                        "code": (
                            "DEMO_ADMIN_ACCOUNT_NOT_CONFIGURED"
                            if is_admin_demo
                            else "DEMO_ACCOUNT_NOT_CONFIGURED"
                        )
                    },
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            )

        try:
            result = login_user(
                email=demo_email,
                password=demo_password,
                remember_me=False,
            )
        except AuthServiceError as exc:
            if exc.code == "INVALID_CREDENTIALS":
                seed_cmd = (
                    "python manage.py seed_demo_account --admin"
                    if is_admin_demo
                    else "python manage.py seed_demo_account"
                )
                return _apply_no_store_headers(
                    error_response(
                        message=(
                            f"Demo {'admin ' if is_admin_demo else ''}account is not ready. "
                            f"Run `{seed_cmd}` to initialize the demo {'admin ' if is_admin_demo else ''}user."
                        ),
                        errors={
                            "code": (
                                "DEMO_ADMIN_ACCOUNT_NOT_SEEDED"
                                if is_admin_demo
                                else "DEMO_ACCOUNT_NOT_SEEDED"
                            )
                        },
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                )
            return _apply_no_store_headers(_service_error_response(exc))

        user = result["user"]
        if is_admin_demo:
            from apps.accounts.constants import UserRole

            has_admin_privileges = bool(
                getattr(user, "role", None) == UserRole.ADMIN.value
                or getattr(user, "is_staff", False)
                or getattr(user, "is_superuser", False)
            )
            if not has_admin_privileges:
                return _apply_no_store_headers(
                    error_response(
                        message=(
                            "Configured demo admin account does not have administrator privileges. "
                            "Re-run `python manage.py seed_demo_account --admin`."
                        ),
                        errors={"code": "DEMO_ADMIN_PRIVILEGE_REQUIRED"},
                        status_code=status.HTTP_403_FORBIDDEN,
                    )
                )

        get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(user).data,
                "remember_me": False,
                "is_demo_session": True,
                "demo_account_type": account_type,
            },
            message=(
                "Signed in with demo admin account successfully."
                if is_admin_demo
                else "Signed in with demo account successfully."
            ),
            status_code=status.HTTP_200_OK,
        )
        set_auth_cookies(
            response,
            access_token=result["access_token"],
            refresh_token=result["refresh_token"],
            remember_me=False,
        )
        return _apply_no_store_headers(response)


