from __future__ import annotations

from rest_framework import serializers

from .models import Edition, Product


class EditionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Edition
        fields = ("code", "name", "features", "updates_months", "price_eur")


class ProductSerializer(serializers.ModelSerializer):
    editions = EditionSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = ("slug", "name", "platform", "category", "is_active", "editions")
