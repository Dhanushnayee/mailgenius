"""DRF API views for Phase 14 Google OAuth 2.0 & Connected Account management.

All endpoints enforce:
- Authentication via CookieJWTAuthentication (`IsVerifiedActiveUser`)
- CSRF protection on unsafe methods (`POST`)
- Strict user ownership scoping
- Scoped rate limiting
- Standardized JSON envelopes (and strict allowlisted 302 SPA redirects for browser callbacks)
- Zero token or secret exposure in responses or logs
"""

from __future__ import annotations

from django.conf import settings
from django.http import HttpResponseRedirect
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.accounts.permissions import IsVerifiedActiveUser
from apps.integrations.exceptions import (
    GoogleIntegrationError,
    GoogleOAuthConsentDeniedError,
)
from apps.integrations.helpers import build_frontend_callback_redirect_url
from apps.integrations.serializers import (
    GoogleAccountSafeSerializer,
    GoogleConnectRequestSerializer,
    GoogleConnectResponseSerializer,
    GoogleStatusResponseSerializer,
)
from apps.integrations.services.account_service import GoogleAccountService
from apps.integrations.services.oauth_service import GoogleOAuthService
from apps.integrations.throttles import (
    GoogleOAuthCallbackThrottle,
    GoogleOAuthConnectThrottle,
    GoogleOAuthDisconnectThrottle,
    GoogleOAuthVerifyThrottle,
)
from core.responses import error_response, success_response


def _get_client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64] or None
    return (request.META.get("REMOTE_ADDR") or "").strip()[:64] or None


def _get_user_agent(request) -> str:
    return (request.META.get("HTTP_USER_AGENT") or "")[:512]


def _should_redirect_callback(request) -> bool:
    """Return True for top-level browser GET redirects, False for explicit JSON API callers."""
    if str(request.query_params.get("response_mode") or "").strip().lower() == "json":
        return False
    if str(request.query_params.get("format") or "").strip().lower() == "json":
        return False
    accept_header = str(request.META.get("HTTP_ACCEPT") or "").lower()
    return "text/html" in accept_header


class GoogleOAuthConnectView(APIView):
    """POST /api/v1/integrations/google/connect/ — initialize OAuth state and return Google auth URL."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GoogleOAuthConnectThrottle]

    def get_oauth_service(self):
        return GoogleOAuthService()

    @extend_schema(
        tags=["Integrations — Google OAuth"],
        summary="Initiate Google OAuth 2.0 connection",
        description=(
            "Generates a short-lived, single-use cryptographic OAuth state tied to the "
            "authenticated user and returns the official Google authorization URL requesting "
            "least-privilege identity scopes (`openid`, `email`, `profile`)."
        ),
        request=GoogleConnectRequestSerializer,
        responses={
            200: GoogleConnectResponseSerializer,
            400: OpenApiResponse(description="Invalid request payload"),
            503: OpenApiResponse(description="Google OAuth or token encryption not configured"),
        },
    )
    def post(self, request):
        from apps.billing.services.entitlement_service import EntitlementService

        EntitlementService().enforce_feature_if_plans_seeded(request.user, "gmail_integration")
        serializer = GoogleConnectRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)

        service = self.get_oauth_service()
        try:
            payload = service.initiate_oauth(
                user=request.user,
                mode=serializer.validated_data.get("mode", "connect"),
                return_target=serializer.validated_data.get("return_target", "settings"),
                draft_id=serializer.validated_data.get("draft_id"),
                ip_address=_get_client_ip(request),
            )
        except GoogleIntegrationError as exc:
            return error_response(
                message=exc.message,
                errors={"code": exc.code},
                status_code=exc.status_code,
            )

        return success_response(
            data=payload,
            message="Google authorization URL generated.",
            status_code=status.HTTP_200_OK,
        )


class GoogleOAuthCallbackView(APIView):
    """GET /api/v1/integrations/google/callback/ — validate state, exchange code, verify identity, link."""

    # AllowAny at DRF gate so browser redirects without an active cookie still produce a clean,
    # safe redirect to the SPA rather than an opaque raw 401 JSON page; user authentication and
    # strict state-to-user ownership binding are enforced inside GoogleOAuthService._consume_state().
    permission_classes = [AllowAny]
    throttle_classes = [GoogleOAuthCallbackThrottle]

    def get_oauth_service(self):
        return GoogleOAuthService()

    @extend_schema(
        tags=["Integrations — Google OAuth"],
        summary="Handle Google OAuth 2.0 callback",
        description=(
            "Validates the cryptographic OAuth state bound to the authenticated user, "
            "exchanges the authorization code server-side, verifies the Google ID token, "
            "and links the verified Google identity."
        ),
        parameters=[
            OpenApiParameter(name="state", type=str, required=True, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="code", type=str, required=False, location=OpenApiParameter.QUERY),
            OpenApiParameter(name="error", type=str, required=False, location=OpenApiParameter.QUERY),
        ],
        responses={
            200: OpenApiResponse(description="Google account linked (JSON mode)"),
            302: OpenApiResponse(description="Redirect back to allowlisted frontend Connected Accounts page"),
            400: OpenApiResponse(description="Invalid/expired state, denied consent, or verification failure"),
            401: OpenApiResponse(description="Authenticated session required"),
            409: OpenApiResponse(description="Google account cannot be linked (conflict)"),
        },
    )
    def get(self, request):
        service = self.get_oauth_service()
        frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:3000")
        redirect_browser = _should_redirect_callback(request)

        try:
            result = service.handle_callback(
                authenticated_user=request.user,
                query_params=request.query_params,
                ip_address=_get_client_ip(request),
                user_agent=_get_user_agent(request),
            )
        except GoogleOAuthConsentDeniedError as exc:
            if redirect_browser:
                url = build_frontend_callback_redirect_url(
                    frontend_base_url=frontend_url,
                    return_target=getattr(exc, "return_target", "settings"),
                    oauth_status="cancelled",
                    error_code=exc.code,
                    draft_id=getattr(exc, "return_draft_id", None),
                )
                return HttpResponseRedirect(url)
            return error_response(
                message=exc.message,
                errors={"code": exc.code},
                status_code=exc.status_code,
            )
        except GoogleIntegrationError as exc:
            if redirect_browser:
                url = build_frontend_callback_redirect_url(
                    frontend_base_url=frontend_url,
                    return_target=getattr(exc, "return_target", "settings"),
                    oauth_status="error",
                    error_code=exc.code,
                    draft_id=getattr(exc, "return_draft_id", None),
                )
                return HttpResponseRedirect(url)
            return error_response(
                message=exc.message,
                errors={"code": exc.code},
                status_code=exc.status_code,
            )

        if redirect_browser:
            if result.get("gmail_send_authorized") and result["return_target"] in {
                "compose",
                "sent",
            }:
                redirect_status = "gmail_send_authorized"
            elif result.get("gmail_authorized") and result["return_target"] in {
                "inbox",
                "inbox_sync",
                "inbox_drafts",
            }:
                redirect_status = "gmail_authorized"
            elif result["is_reauthorization"]:
                redirect_status = "reauthorized"
            else:
                redirect_status = "connected"
            url = build_frontend_callback_redirect_url(
                frontend_base_url=frontend_url,
                return_target=result["return_target"],
                oauth_status=redirect_status,
                draft_id=result.get("return_draft_id"),
            )
            return HttpResponseRedirect(url)

        return success_response(
            data={
                "connected": True,
                "is_reauthorization": result["is_reauthorization"],
                "gmail_authorized": bool(result.get("gmail_authorized")),
                "gmail_send_authorized": bool(result.get("gmail_send_authorized")),
                "return_draft_id": result.get("return_draft_id"),
                "account": result["account"],
            },
            message=(
                "Google account reauthorized successfully."
                if result["is_reauthorization"]
                else "Google account connected successfully."
            ),
            status_code=status.HTTP_200_OK,
        )


class GoogleConnectionStatusView(APIView):
    """GET /api/v1/integrations/google/status/ — return safe connection status and granted scopes."""

    permission_classes = [IsVerifiedActiveUser]

    def get_account_service(self):
        return GoogleAccountService()

    @extend_schema(
        tags=["Integrations — Google OAuth"],
        summary="Get Google account connection status",
        responses={200: GoogleStatusResponseSerializer},
    )
    def get(self, request):
        service = self.get_account_service()
        payload = service.build_status_payload(request.user)
        return success_response(
            data=payload,
            message="Google connection status retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GoogleAccountDetailView(APIView):
    """GET /api/v1/integrations/google/account/ — return safe details of the linked Google account."""

    permission_classes = [IsVerifiedActiveUser]

    def get_account_service(self):
        return GoogleAccountService()

    @extend_schema(
        tags=["Integrations — Google OAuth"],
        summary="Get connected Google account details",
        responses={
            200: GoogleAccountSafeSerializer,
            404: OpenApiResponse(description="No active Google account connected"),
        },
    )
    def get(self, request):
        service = self.get_account_service()
        connection = service.get_active_connection(request.user)
        if not connection:
            return error_response(
                message="No Google account is currently connected.",
                errors={"code": "google_account_not_connected"},
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return success_response(
            data={"account": service.serialize_safe_account(connection)},
            message="Connected Google account details retrieved.",
            status_code=status.HTTP_200_OK,
        )


class GoogleConnectionVerifyView(APIView):
    """POST /api/v1/integrations/google/verify/ — verify active Google credentials and profile."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GoogleOAuthVerifyThrottle]

    def get_account_service(self):
        return GoogleAccountService()

    @extend_schema(
        tags=["Integrations — Google OAuth"],
        summary="Verify active Google account connection",
        request=None,
        responses={
            200: GoogleStatusResponseSerializer,
            401: OpenApiResponse(description="Connection expired or revoked; reauthorization required"),
            404: OpenApiResponse(description="No active Google connection"),
            502: OpenApiResponse(description="Upstream Google verification error"),
        },
    )
    def post(self, request):
        service = self.get_account_service()
        if not service.get_active_connection(request.user):
            return error_response(
                message="No Google account is currently connected.",
                errors={"code": "google_account_not_connected"},
                status_code=status.HTTP_404_NOT_FOUND,
            )

        try:
            service.verify_connection(
                request.user,
                ip_address=_get_client_ip(request),
                user_agent=_get_user_agent(request),
            )
        except GoogleIntegrationError as exc:
            return error_response(
                message=exc.message,
                errors={
                    "code": exc.code,
                    "status": service.build_status_payload(request.user),
                },
                status_code=exc.status_code,
            )

        return success_response(
            data=service.build_status_payload(request.user),
            message="Google account connection verified successfully.",
            status_code=status.HTTP_200_OK,
        )


class GoogleConnectionDisconnectView(APIView):
    """POST /api/v1/integrations/google/disconnect/ — revoke token and disconnect Google account."""

    permission_classes = [IsVerifiedActiveUser]
    throttle_classes = [GoogleOAuthDisconnectThrottle]

    def get_account_service(self):
        return GoogleAccountService()

    @extend_schema(
        tags=["Integrations — Google OAuth"],
        summary="Disconnect Google account",
        request=None,
        responses={200: GoogleStatusResponseSerializer},
    )
    def post(self, request):
        service = self.get_account_service()
        outcome = service.disconnect_connection(
            request.user,
            ip_address=_get_client_ip(request),
            user_agent=_get_user_agent(request),
        )
        status_payload = service.build_status_payload(request.user)
        return success_response(
            data={
                **status_payload,
                "disconnected": outcome["disconnected"],
                "provider_revoked": outcome["provider_revoked"],
                "already_disconnected": outcome["already_disconnected"],
            },
            message=(
                "Google account disconnected."
                if outcome["disconnected"]
                else "No active Google account was connected."
            ),
            status_code=status.HTTP_200_OK,
        )
