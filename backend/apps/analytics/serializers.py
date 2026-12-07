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


class AdminPlanUpsertSerializer(serializers.Serializer):
    code = serializers.SlugField(max_length=48, required=False)
    name = serializers.CharField(max_length=80, required=False)
    description = serializers.CharField(max_length=600, required=False, allow_blank=True)
    billing_interval = serializers.CharField(max_length=16, required=False)
    price_amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    currency = serializers.CharField(max_length=8, required=False)
    is_active = serializers.BooleanField(required=False)
    is_public = serializers.BooleanField(required=False)
    display_order = serializers.IntegerField(min_value=0, max_value=999, required=False)
    trial_days = serializers.IntegerField(min_value=0, max_value=365, required=False)
    grace_period_days = serializers.IntegerField(min_value=0, max_value=90, required=False)
    features = serializers.DictField(child=serializers.BooleanField(), required=False)
    limits = serializers.DictField(child=serializers.IntegerField(min_value=0), required=False)
