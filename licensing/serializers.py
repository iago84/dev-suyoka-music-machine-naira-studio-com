from __future__ import annotations

from rest_framework import serializers

from catalog.models import Product
from .models import Activation, Entitlement, License


class EntitlementSerializer(serializers.ModelSerializer):
    product = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = Entitlement
        fields = ("product", "features", "updates_until")


class LicenseSerializer(serializers.ModelSerializer):
    product = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = License
        fields = ("key", "product", "status", "max_activations", "updates_until", "issued_at")


class ActivationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Activation
        fields = ("machine_id", "platform", "os", "app_version", "first_seen", "last_seen", "revoked")


class ActivateRequestSerializer(serializers.Serializer):
    license_key = serializers.CharField()
    product = serializers.CharField()
    machine_id = serializers.CharField()
    app_version = serializers.CharField(required=False, allow_blank=True)
    platform = serializers.CharField(required=False, allow_blank=True)
    os = serializers.CharField(required=False, allow_blank=True)


class ValidateRequestSerializer(serializers.Serializer):
    token = serializers.CharField(required=False, allow_blank=True)
    license_key = serializers.CharField(required=False, allow_blank=True)
    machine_id = serializers.CharField(required=False, allow_blank=True)
    app_version = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if not attrs.get("token") and not attrs.get("license_key"):
            raise serializers.ValidationError("Se requiere 'token' o 'license_key'.")
        return attrs


class ProductSlugField(serializers.SlugRelatedField):
    def __init__(self, **kwargs):
        super().__init__(slug_field="slug", queryset=Product.objects.all(), **kwargs)
