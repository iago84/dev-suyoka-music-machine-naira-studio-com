from __future__ import annotations

from rest_framework import serializers

from .models import Backer, Customer


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ("email", "name", "country", "locale")


class BackerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Backer
        fields = (
            "backer_number",
            "email",
            "name",
            "pledge_tier",
            "pledge_amount_eur",
            "redeemed_at",
        )
