"""Standardized JSON response envelope helpers for /api/v1/ endpoints."""

from rest_framework import status
from rest_framework.response import Response

_ENVELOPE_KEYS = {"success", "message", "data", "errors"}


def is_enveloped(payload):
    """Return True if payload already follows the standard response envelope."""
    return isinstance(payload, dict) and _ENVELOPE_KEYS.issubset(payload.keys())


def success_response(
    data=None,
    message="Request completed successfully",
    status_code=status.HTTP_200_OK,
    headers=None,
):
    """Return a uniform success Response without double-wrapping."""
    if is_enveloped(data):
        return Response(data, status=status_code, headers=headers)

    payload = {
        "success": True,
        "message": message,
        "data": {} if data is None else data,
        "errors": None,
    }
    return Response(payload, status=status_code, headers=headers)


def error_response(
    message="Request failed",
    errors=None,
    status_code=status.HTTP_400_BAD_REQUEST,
    headers=None,
):
    """Return a uniform error Response with safe payload structure."""
    payload = {
        "success": False,
        "message": message,
        "data": None,
        "errors": errors,
    }
    return Response(payload, status=status_code, headers=headers)
