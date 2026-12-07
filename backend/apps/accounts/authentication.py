"""HttpOnly cookie-backed JWT authentication class with CSRF enforcement."""

from django.conf import settings
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import exceptions
from rest_framework.authentication import CSRFCheck
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken, TokenError


def enforce_csrf_for_request(request):
    """Run Django's CSRF validation for unsafe requests relying on browser cookies."""
    check = CSRFCheck(lambda _req: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF verification failed: {reason}")


class CookieJWTAuthentication(JWTAuthentication):
    """Authenticate requests from the HttpOnly access cookie and enforce CSRF on writes.

    Also ignores absent cookies cleanly so AllowAny endpoints behave normally while
    IsAuthenticated endpoints return 401 Unauthorized.
    """

    def authenticate(self, request):
        cookie_name = getattr(settings, "AUTH_ACCESS_COOKIE_NAME", "mg_access_token")
        raw_token = request.COOKIES.get(cookie_name)
        if not raw_token:
            return None

        try:
            validated_token = self.get_validated_token(raw_token)
            user = self.get_user(validated_token)
        except (InvalidToken, TokenError, AuthenticationFailed) as exc:
            raise exceptions.AuthenticationFailed(
                "Authentication credentials have expired or are invalid."
            ) from exc

        if (
            not user.is_active
            or getattr(user, "suspended_at", None) is not None
            or not user.is_email_verified
        ):
            raise exceptions.AuthenticationFailed(
                "Account is suspended, inactive, or email address has not been verified."
            )

        if request.method not in ("GET", "HEAD", "OPTIONS", "TRACE"):
            enforce_csrf_for_request(request)

        return user, validated_token


class CookieJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    """Register CookieJWTAuthentication with drf-spectacular OpenAPI schema generation."""

    target_class = "apps.accounts.authentication.CookieJWTAuthentication"
    name = "cookieJwtAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": getattr(settings, "AUTH_ACCESS_COOKIE_NAME", "mg_access_token"),
        }
