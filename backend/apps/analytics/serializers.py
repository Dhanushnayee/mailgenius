"""DRF request serializers for Phase 19 Admin action endpoints."""

from __future__ import annotations

from rest_framework import serializers


class AdminSuspendUserSerializer(serializers.Serializer):
    reason = serializers.CharField(min_length=5, max_length=300)
    confirmed = serializers.BooleanField(default=False)


class AdminReactivateUserSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class AdminChangeRoleSerializer(serializers.Serializer):
    role = serializers.CharField(max_length=32)
    reason = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")
    confirmed = serializers.BooleanField(default=False)
