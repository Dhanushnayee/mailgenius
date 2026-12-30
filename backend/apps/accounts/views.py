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
from apps.accounts.services.account_security_pure import is_user_account_eligible
from apps.accounts.services.demo_service import (
    DEFAULT_DEMO_USER_ROLE,
    DemoAuthError,
    authenticate_demo_user,
    ensure_demo_account,
    resolve_demo_admin_config,
    resolve_demo_user_config,
    validate_demo_account_isolation,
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

        csrf_token = get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(result["user"]).data,
                "csrf_token": csrf_token,
            },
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

        csrf_token = get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(result["user"]).data,
                "remember_me": result["remember_me"],
                "csrf_token": csrf_token,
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

        csrf_token = get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(result["user"]).data,
                "csrf_token": csrf_token,
            },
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
        csrf_token = get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(request.user).data,
                "csrf_token": csrf_token,
            },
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
    cfg = resolve_demo_user_config()
    return cfg["enabled"], cfg["email"], cfg["password"]


def _resolve_demo_admin_settings():
    """Read server-side demo admin login configuration (never exposed to clients)."""
    cfg = resolve_demo_admin_config()
    return cfg["enabled"], cfg["email"], cfg["password"]


@method_decorator(never_cache, name="dispatch")
class DemoAuthConfigView(APIView):
    """Return demo login availability status without ever exposing demo credentials publicly.

    Enabled by default across production, preview, and development unless explicitly disabled
    via `DEMO_ACCOUNT_ENABLED=False`.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Authentication"],
        summary="Check whether demo login is enabled in this environment",
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        user_cfg = resolve_demo_user_config()
        admin_cfg = resolve_demo_admin_config()

        if not user_cfg["enabled"]:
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
        account_ready = False
        try:
            demo_user = user_model.objects.filter(email=user_cfg["email"]).first()
            if demo_user is None or not is_user_account_eligible(demo_user):
                demo_user, _created = ensure_demo_account(
                    raw_email=user_cfg["email"],
                    raw_password=user_cfg["password"],
                    raw_full_name=user_cfg["full_name"],
                    role=DEFAULT_DEMO_USER_ROLE,
                    is_staff=False,
                    sync_existing_fields=False,
                )
            else:
                validate_demo_account_isolation(demo_user, is_admin_demo=False)
            account_ready = bool(
                demo_user
                and is_user_account_eligible(demo_user)
                and not getattr(demo_user, "is_staff", False)
                and not getattr(demo_user, "is_superuser", False)
            )
        except DemoAuthError:
            account_ready = False

        admin_account_ready = (
            user_model.objects.filter(
                email=admin_cfg["email"],
                is_active=True,
                is_email_verified=True,
            )
            .filter(Q(role=UserRole.ADMIN.value) | Q(is_staff=True) | Q(is_superuser=True))
            .exists()
            if admin_cfg["configured"]
            else False
        )

        return _apply_no_store_headers(
            success_response(
                data={
                    "enabled": True,
                    "account_ready": account_ready,
                    "admin_enabled": admin_cfg["configured"],
                    "admin_account_ready": admin_account_ready,
                },
                message="Demo login availability retrieved.",
                status_code=status.HTTP_200_OK,
            )
        )


@method_decorator(never_cache, name="dispatch")
class DemoLoginView(APIView):
    """Authenticate the isolated demo user or demo admin account server-side via real JWT auth.

    Security guarantees:
    - Enabled by default across environments; respects explicit `DEMO_ACCOUNT_ENABLED=False`
    - Never exposes demo credentials to the frontend or public APIs
    - Idempotently provisions/retrieves only the designated isolated demo account
    - Never bypasses authentication or email OTP verification for normal users
    - Verifies admin role/staff privilege when account_type='admin'
    - Issues standard HttpOnly JWT access and refresh cookies via set_auth_cookies()
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthLoginThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Sign in using the isolated demo user or configured demo admin account",
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid demo account_type"),
            403: OpenApiResponse(description="Demo login is disabled in this environment"),
            503: OpenApiResponse(description="Demo account is unavailable or misconfigured"),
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
        try:
            result = authenticate_demo_user(account_type=account_type)
        except DemoAuthError as exc:
            return _apply_no_store_headers(
                error_response(
                    message=exc.message,
                    errors=exc.errors,
                    status_code=exc.status_code,
                )
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        user = result["user"]
        csrf_token = get_token(request)
        response = success_response(
            data={
                "user": UserPublicSerializer(user).data,
                "remember_me": False,
                "is_demo_session": True,
                "demo_account_type": account_type,
                "csrf_token": csrf_token,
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


