"""Centralized DRF and Django exception handlers returning safe error envelopes.

Never exposes raw stack traces, SQL errors, connection strings, or secrets.
"""

import logging

from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DatabaseError
from django.http import Http404, JsonResponse
from rest_framework import exceptions as drf_exceptions
from rest_framework import status
from rest_framework.views import exception_handler as drf_default_exception_handler

from core.middleware import get_current_request_id
from core.responses import error_response, is_enveloped

logger = logging.getLogger("mailgenius.exceptions")

_STATUS_MESSAGES = {
    status.HTTP_400_BAD_REQUEST: "Validation failed",
    status.HTTP_401_UNAUTHORIZED: "Authentication credentials were not provided or are invalid.",
    status.HTTP_403_FORBIDDEN: "You do not have permission to perform this action.",
    status.HTTP_404_NOT_FOUND: "The requested resource was not found.",
    status.HTTP_405_METHOD_NOT_ALLOWED: "This HTTP method is not allowed for this endpoint.",
    status.HTTP_409_CONFLICT: "The request conflicts with the current state of the resource.",
    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE: "The uploaded payload exceeds the allowed size.",
    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE: "Unsupported media type.",
    status.HTTP_429_TOO_MANY_REQUESTS: "Too many requests. Please wait briefly and try again.",
}


def custom_exception_handler(exc, context):
    """Normalize all DRF and unhandled errors into the standard error envelope."""
    request = context.get("request") if isinstance(context, dict) else None
    request_id = getattr(request, "request_id", None) or get_current_request_id()

    from apps.billing.exceptions import BillingError

    if isinstance(exc, BillingError):
        return error_response(
            message=exc.message,
            errors={
                "code": exc.code,
                "details": exc.details,
                "request_id": request_id,
            },
            status_code=exc.status_code,
        )

    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            exc = drf_exceptions.ValidationError(exc.message_dict)
        else:
            exc = drf_exceptions.ValidationError(exc.messages)

    response = drf_default_exception_handler(exc, context)

    if response is not None:
        if is_enveloped(response.data):
            return response

        status_code = response.status_code
        default_msg = _STATUS_MESSAGES.get(status_code, "Request failed")
        raw_data = response.data

        if isinstance(exc, drf_exceptions.ValidationError):
            if isinstance(raw_data, dict):
                errors = raw_data
            elif isinstance(raw_data, list):
                errors = {"non_field_errors": [str(item) for item in raw_data]}
            else:
                errors = {"detail": [str(raw_data)]}
            message = "Validation failed"
        elif isinstance(exc, Http404 | drf_exceptions.NotFound):
            message = _STATUS_MESSAGES[status.HTTP_404_NOT_FOUND]
            errors = {"code": "NOT_FOUND", "request_id": request_id}
        elif isinstance(exc, PermissionDenied | drf_exceptions.PermissionDenied):
            message = _STATUS_MESSAGES[status.HTTP_403_FORBIDDEN]
            errors = {"code": "FORBIDDEN", "request_id": request_id}
        elif isinstance(exc, drf_exceptions.Throttled):
            message = _STATUS_MESSAGES[status.HTTP_429_TOO_MANY_REQUESTS]
            errors = {
                "code": "RATE_LIMITED",
                "retry_after_seconds": exc.wait,
                "request_id": request_id,
            }
        else:
            detail_text = (
                str(raw_data["detail"])
                if isinstance(raw_data, dict) and "detail" in raw_data
                else default_msg
            )
            message = detail_text
            errors = {
                "code": getattr(exc, "default_code", "API_ERROR").upper(),
                "request_id": request_id,
            }

        wrapped = error_response(message=message, errors=errors, status_code=status_code)
        for header, value in response.headers.items():
            if header.lower() not in {"content-type", "content-length"}:
                wrapped[header] = value
        return wrapped

    if isinstance(exc, DatabaseError):
        logger.error(
            "Database error during request handling (type=%s)",
            exc.__class__.__name__,
            exc_info=False,
        )
        return error_response(
            message="The service is temporarily unavailable. Please try again shortly.",
            errors={"code": "SERVICE_UNAVAILABLE", "request_id": request_id},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    logger.exception(
        "Unhandled server exception (type=%s)",
        exc.__class__.__name__,
    )
    return error_response(
        message="An unexpected error occurred. Please try again later.",
        errors={"code": "INTERNAL_ERROR", "request_id": request_id},
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )


def bad_request_view(request, exception=None):
    """Django 400 JSON handler."""
    request_id = getattr(request, "request_id", get_current_request_id())
    return JsonResponse(
        {
            "success": False,
            "message": "Bad request.",
            "data": None,
            "errors": {"code": "BAD_REQUEST", "request_id": request_id},
        },
        status=status.HTTP_400_BAD_REQUEST,
    )


def not_found_view(request, exception=None):
    """Django 404 JSON handler."""
    request_id = getattr(request, "request_id", get_current_request_id())
    return JsonResponse(
        {
            "success": False,
            "message": "The requested resource was not found.",
            "data": None,
            "errors": {"code": "NOT_FOUND", "request_id": request_id},
        },
        status=status.HTTP_404_NOT_FOUND,
    )


def server_error_view(request):
    """Django 500 JSON handler (never exposes tracebacks)."""
    request_id = getattr(request, "request_id", get_current_request_id())
    return JsonResponse(
        {
            "success": False,
            "message": "An unexpected error occurred. Please try again later.",
            "data": None,
            "errors": {"code": "INTERNAL_ERROR", "request_id": request_id},
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
