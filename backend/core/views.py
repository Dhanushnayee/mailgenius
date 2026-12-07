"""Infrastructure health and database readiness endpoints.

Note: Liveness (/health/) and readiness (/health/ready/) intentionally return
compact flat JSON payloads compatible with Render/Kubernetes probes and the
Phase 2 contract. Neither endpoint ever exposes credentials, hostnames, or SQL.
"""

import logging

from django.db import DatabaseError, connections
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import status
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    throttle_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

logger = logging.getLogger("mailgenius.health")


@extend_schema(
    tags=["Infrastructure"],
    summary="Application liveness probe",
    responses={200: OpenApiTypes.OBJECT},
)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def health_check(request):
    """Application liveness probe (does not query external dependencies)."""
    return Response(
        {
            "status": "healthy",
            "service": "mailgenius-backend",
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(
    tags=["Infrastructure"],
    summary="Database readiness probe",
    responses={200: OpenApiTypes.OBJECT, 503: OpenApiTypes.OBJECT},
)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([])
def readiness_check(request):
    """Verify PostgreSQL connectivity and return a safe readiness status."""
    try:
        connection = connections["default"]
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            row = cursor.fetchone()
        if row is None or row[0] != 1:
            raise DatabaseError("Unexpected readiness query result.")
    except Exception as exc:  # noqa: BLE001 — fail closed without leaking DB details
        logger.warning(
            "Database readiness check failed (error_type=%s)",
            exc.__class__.__name__,
        )
        return Response(
            {
                "status": "not_ready",
                "service": "mailgenius-backend",
                "checks": {
                    "database": "unavailable",
                },
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return Response(
        {
            "status": "ready",
            "service": "mailgenius-backend",
            "checks": {
                "database": "ok",
            },
        },
        status=status.HTTP_200_OK,
    )
