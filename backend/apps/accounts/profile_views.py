"""Thin DRF APIView layer for Phase 06 profiles, avatars, onboarding, preferences & account."""

import json

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.views import APIView

from apps.accounts.authentication import CookieJWTAuthentication
from apps.accounts.constants import ONBOARDING_MAX_STEP
from apps.accounts.permissions import IsVerifiedActiveUser
from apps.accounts.profile_serializers import (
    AccountDeletionConfirmSerializer,
    AccountDeletionRequestSerializer,
    AvatarUploadSerializer,
    ChangePasswordSerializer,
    EmailChangeConfirmSerializer,
    EmailChangeRequestSerializer,
    OnboardingCompleteSerializer,
    OnboardingProgressSerializer,
    ProfileUpdateSerializer,
    UserPreferencesSerializer,
    UserPreferencesUpdateSerializer,
    UserProfileSerializer,
)
from apps.accounts.serializers import StandardEnvelopeSerializer, UserPublicSerializer
from apps.accounts.services.account_service import (
    build_personal_data_export,
    change_user_password,
    confirm_account_deletion,
    confirm_email_change,
    request_account_deletion,
    request_email_change,
)
from apps.accounts.services.auth_service import AuthServiceError, extract_client_metadata
from apps.accounts.services.avatar_service import (
    open_own_avatar,
    remove_user_avatar,
    upload_user_avatar,
)
from apps.accounts.services.profile_service import (
    complete_onboarding,
    get_or_create_preferences,
    get_or_create_profile,
    save_onboarding_progress,
    update_user_preferences,
    update_user_profile,
)
from apps.accounts.services.token_service import clear_auth_cookies, set_auth_cookies
from apps.accounts.throttles import (
    AccountDeleteThrottle,
    AccountExportThrottle,
    ChangePasswordThrottle,
    EmailChangeThrottle,
    ProfileAvatarThrottle,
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


def _build_onboarding_payload(user, profile, prefs):
    return {
        "onboarding_completed": profile.onboarding_completed,
        "onboarding_completed_at": (
            profile.onboarding_completed_at.isoformat()
            if profile.onboarding_completed_at
            else None
        ),
        "current_step": profile.onboarding_current_step,
        "total_steps": ONBOARDING_MAX_STEP,
        "skipped_steps": list(profile.onboarding_skipped_steps or []),
        "user": UserPublicSerializer(user).data,
        "profile": UserProfileSerializer(profile).data,
        "preferences": UserPreferencesSerializer(prefs).data,
    }


@method_decorator(never_cache, name="dispatch")
class ProfileView(APIView):
    """Retrieve or partially update the currently authenticated user's own profile."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Profile"],
        summary="Get current user's profile",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def get(self, request):
        profile = get_or_create_profile(request.user)
        response = success_response(
            data={
                "profile": UserProfileSerializer(profile).data,
                "user": UserPublicSerializer(request.user).data,
            },
            message="Profile retrieved successfully.",
        )
        return _apply_no_store_headers(response)

    @extend_schema(
        tags=["Profile"],
        summary="Update current user's profile",
        request=ProfileUpdateSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Validation error or restricted field rejected"),
            401: OpenApiResponse(description="Authentication required"),
            409: OpenApiResponse(description="Concurrent edit version conflict"),
        },
    )
    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            profile = update_user_profile(
                user=request.user,
                validated_data=serializer.validated_data,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={
                "profile": UserProfileSerializer(profile).data,
                "user": UserPublicSerializer(request.user).data,
            },
            message="Profile updated successfully.",
        )
        return _apply_no_store_headers(response)


class ProfileAvatarView(APIView):
    """Authenticated private avatar download, upload, replacement, and removal."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    parser_classes = [MultiPartParser, FormParser]

    def get_throttles(self):
        if self.request.method in ("POST", "DELETE"):
            return [ProfileAvatarThrottle()]
        return super().get_throttles()

    @extend_schema(
        tags=["Profile"],
        summary="Stream authenticated user's own private avatar image",
        responses={
            200: OpenApiResponse(description="Image bytes (JPEG, PNG, or WebP)"),
            401: OpenApiResponse(description="Authentication required"),
            404: OpenApiResponse(description="No avatar uploaded"),
        },
    )
    def get(self, request):
        profile = get_or_create_profile(request.user)
        try:
            file_handle, content_type = open_own_avatar(user=request.user, profile=profile)
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        with file_handle:
            avatar_bytes = file_handle.read()

        response = HttpResponse(avatar_bytes, content_type=content_type)
        response["Content-Length"] = str(len(avatar_bytes))
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, max-age=300"
        response["Content-Disposition"] = "inline"
        return response

    @extend_schema(
        tags=["Profile"],
        summary="Upload or replace current user's profile picture",
        request=AvatarUploadSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid format, MIME type, image, or size limit"),
            401: OpenApiResponse(description="Authentication required"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request):
        uploaded_file = request.FILES.get("avatar")
        profile = get_or_create_profile(request.user)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            profile = upload_user_avatar(
                user=request.user,
                profile=profile,
                uploaded_file=uploaded_file,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={
                "profile": UserProfileSerializer(profile).data,
                "user": UserPublicSerializer(request.user).data,
            },
            message="Profile picture updated successfully.",
        )
        return _apply_no_store_headers(response)

    @extend_schema(
        tags=["Profile"],
        summary="Remove current user's profile picture",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
        },
    )
    def delete(self, request):
        profile = get_or_create_profile(request.user)
        ip_address, user_agent = extract_client_metadata(request)

        profile = remove_user_avatar(
            user=request.user,
            profile=profile,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        response = success_response(
            data={
                "profile": UserProfileSerializer(profile).data,
                "user": UserPublicSerializer(request.user).data,
            },
            message="Profile picture removed.",
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class OnboardingProgressView(APIView):
    """Retrieve or persist step-by-step first-time onboarding progress."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Onboarding"],
        summary="Get onboarding progress and saved step data",
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        profile = get_or_create_profile(request.user)
        prefs = get_or_create_preferences(request.user)
        response = success_response(
            data=_build_onboarding_payload(request.user, profile, prefs),
            message="Onboarding progress retrieved.",
        )
        return _apply_no_store_headers(response)

    @extend_schema(
        tags=["Onboarding"],
        summary="Save onboarding step progress or explicitly restart onboarding",
        request=OnboardingProgressSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Validation error"),
        },
    )
    def patch(self, request):
        serializer = OnboardingProgressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            profile, prefs = save_onboarding_progress(
                user=request.user,
                validated_data=serializer.validated_data,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        message = (
            "Onboarding restarted."
            if serializer.validated_data.get("restart")
            else "Onboarding progress saved."
        )
        response = success_response(
            data=_build_onboarding_payload(request.user, profile, prefs),
            message=message,
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class OnboardingCompleteView(APIView):
    """Persist final onboarding selections and mark onboarding completed."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Onboarding"],
        summary="Complete first-time onboarding",
        request=OnboardingCompleteSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Missing required information or validation error"),
        },
    )
    def post(self, request):
        serializer = OnboardingCompleteSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            profile, prefs = complete_onboarding(
                user=request.user,
                validated_data=serializer.validated_data,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data=_build_onboarding_payload(request.user, profile, prefs),
            message="Onboarding completed successfully. Welcome to MailGenius AI!",
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class PreferencesView(APIView):
    """Retrieve or partially update AI writing, application, and notification preferences."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]

    @extend_schema(
        tags=["Preferences"],
        summary="Get current user's preferences",
        responses={200: StandardEnvelopeSerializer},
    )
    def get(self, request):
        prefs = get_or_create_preferences(request.user)
        response = success_response(
            data={"preferences": UserPreferencesSerializer(prefs).data},
            message="Preferences retrieved successfully.",
        )
        return _apply_no_store_headers(response)

    @extend_schema(
        tags=["Preferences"],
        summary="Update current user's preferences",
        request=UserPreferencesUpdateSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Validation error"),
            409: OpenApiResponse(description="Concurrent edit version conflict"),
        },
    )
    def patch(self, request):
        serializer = UserPreferencesUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            prefs = update_user_preferences(
                user=request.user,
                validated_data=serializer.validated_data,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={"preferences": UserPreferencesSerializer(prefs).data},
            message="Preferences saved successfully.",
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class ChangePasswordView(APIView):
    """Change the authenticated user's password and revoke other active refresh tokens."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [ChangePasswordThrottle]

    @extend_schema(
        tags=["Authentication"],
        summary="Change password for the currently signed-in user",
        request=ChangePasswordSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid current password or weak new password"),
            401: OpenApiResponse(description="Authentication required"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        keep_current = serializer.validated_data["keep_current_session"]
        refresh_cookie_name = getattr(settings, "AUTH_REFRESH_COOKIE_NAME", "mg_refresh_token")
        remember_me = False
        raw_refresh = request.COOKIES.get(refresh_cookie_name)
        if raw_refresh:
            from rest_framework_simplejwt.exceptions import TokenError
            from rest_framework_simplejwt.tokens import RefreshToken

            try:
                remember_me = bool(RefreshToken(raw_refresh).get("rem", False))
            except TokenError:
                remember_me = False

        try:
            result = change_user_password(
                user=request.user,
                current_password=serializer.validated_data["current_password"],
                new_password=serializer.validated_data["new_password"],
                keep_current_session=keep_current,
                remember_me=remember_me,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={
                "password_changed": True,
                "revoked_sessions": result["revoked_sessions"],
                "session_kept": bool(result["tokens"]),
            },
            message=(
                "Password updated. Other active sessions have been signed out."
                if result["tokens"]
                else "Password updated and all sessions were signed out. Please sign in again."
            ),
        )
        if result["tokens"]:
            set_auth_cookies(
                response,
                access_token=result["tokens"]["access_token"],
                refresh_token=result["tokens"]["refresh_token"],
                remember_me=result["tokens"]["remember_me"],
            )
        else:
            clear_auth_cookies(response)
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class EmailChangeRequestView(APIView):
    """Initiate a password-reauthenticated, OTP-verified email address change."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [EmailChangeThrottle]

    @extend_schema(
        tags=["Account"],
        summary="Request a verified email address change",
        request=EmailChangeRequestSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid password or email"),
            409: OpenApiResponse(description="Email address already in use"),
            429: OpenApiResponse(description="Cooldown or rate limit active"),
            503: OpenApiResponse(description="Email delivery provider unavailable/unconfigured"),
        },
    )
    def post(self, request):
        serializer = EmailChangeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = request_email_change(
                user=request.user,
                current_password=serializer.validated_data["current_password"],
                new_email=serializer.validated_data["new_email"],
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={
                "pending_email": result["pending_email"],
                "expires_at": result["expires_at"].isoformat(),
                "cooldown_seconds": result["cooldown_seconds"],
            },
            message=(
                "Verification code sent to your new email address. "
                "Your current email stays active until confirmed."
            ),
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class EmailChangeConfirmView(APIView):
    """Confirm an email address change using the 6-digit single-use OTP sent to the new address."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [EmailChangeThrottle]

    @extend_schema(
        tags=["Account"],
        summary="Confirm email address change with 6-digit OTP",
        request=EmailChangeConfirmSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid or expired OTP"),
            409: OpenApiResponse(description="Email address claimed by another account"),
            429: OpenApiResponse(description="Attempt or rate limit exceeded"),
        },
    )
    def post(self, request):
        serializer = EmailChangeConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = confirm_email_change(
                user=request.user,
                otp_code=serializer.validated_data["otp"],
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        if "error" in result:
            return _apply_no_store_headers(_service_error_response(result["error"]))

        profile = get_or_create_profile(result["user"])
        response = success_response(
            data={
                "user": UserPublicSerializer(result["user"]).data,
                "profile": UserProfileSerializer(profile).data,
            },
            message="Your verified email address has been updated.",
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class AccountDataExportView(APIView):
    """Generate and download an authenticated export of the user's own personal data."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AccountExportThrottle]

    @extend_schema(
        tags=["Account"],
        summary="Export authenticated user's own personal data (JSON)",
        responses={
            200: StandardEnvelopeSerializer,
            401: OpenApiResponse(description="Authentication required"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def get(self, request):
        ip_address, user_agent = extract_client_metadata(request)
        export_payload = build_personal_data_export(
            user=request.user,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        if str(request.query_params.get("download", "")).lower() in ("1", "true", "yes"):
            date_stamp = timezone.now().strftime("%Y%m%d")
            filename = f"mailgenius-account-export-{date_stamp}.json"
            body = json.dumps(export_payload, indent=2, ensure_ascii=False)
            response = HttpResponse(body, content_type="application/json; charset=utf-8")
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            response["X-Content-Type-Options"] = "nosniff"
            return _apply_no_store_headers(response)

        response = success_response(
            data={"export": export_payload},
            message="Personal data export generated successfully.",
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class AccountDeletionRequestView(APIView):
    """Step 1: Verify password and issue a single-use hashed account deletion confirmation token."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AccountDeleteThrottle]

    @extend_schema(
        tags=["Account"],
        summary="Initiate account deletion request (requires current password)",
        request=AccountDeletionRequestSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid current password"),
            429: OpenApiResponse(description="Rate limit exceeded"),
        },
    )
    def post(self, request):
        serializer = AccountDeletionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = request_account_deletion(
                user=request.user,
                current_password=serializer.validated_data["current_password"],
                reason=serializer.validated_data.get("reason", ""),
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        response = success_response(
            data={
                "confirmation_token": result["confirmation_token"],
                "required_phrase": result["required_phrase"],
                "expires_at": result["expires_at"].isoformat(),
                "grace_period_days": result["grace_period_days"],
            },
            message=(
                "Deletion request initiated. Review the consequences carefully and submit "
                "the final confirmation before the token expires."
            ),
        )
        return _apply_no_store_headers(response)


@method_decorator(never_cache, name="dispatch")
class AccountDeletionConfirmView(APIView):
    """Step 2: Confirm account deletion, scrub PII, revoke all sessions, and clear cookies."""

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [AccountDeleteThrottle]

    @extend_schema(
        tags=["Account"],
        summary="Confirm account deletion and deactivate account",
        request=AccountDeletionConfirmSerializer,
        responses={
            200: StandardEnvelopeSerializer,
            400: OpenApiResponse(description="Invalid password, phrase, or confirmation token"),
            429: OpenApiResponse(description="Attempt or rate limit exceeded"),
        },
    )
    def post(self, request):
        serializer = AccountDeletionConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_address, user_agent = extract_client_metadata(request)

        try:
            result = confirm_account_deletion(
                user=request.user,
                confirmation_token=serializer.validated_data["confirmation_token"],
                confirmation_phrase=serializer.validated_data["confirmation_phrase"],
                current_password=serializer.validated_data["current_password"],
                ip_address=ip_address,
                user_agent=user_agent,
            )
        except AuthServiceError as exc:
            return _apply_no_store_headers(_service_error_response(exc))

        if "error" in result:
            return _apply_no_store_headers(_service_error_response(result["error"]))

        response = success_response(
            data={
                "deleted": True,
                "deleted_at": result["deleted_at"].isoformat(),
                "scheduled_purge_at": result["scheduled_purge_at"].isoformat(),
                "grace_period_days": result["grace_period_days"],
                "revoked_sessions": result["revoked_sessions"],
            },
            message=(
                "Your account has been deactivated, active sessions were signed out, "
                "and profile data was scrubbed per our retention policy."
            ),
            status_code=status.HTTP_200_OK,
        )
        clear_auth_cookies(response)
        return _apply_no_store_headers(response)
