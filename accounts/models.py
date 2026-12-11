from __future__ import annotations

from django.conf import settings
from django.db import models


class Customer(models.Model):
    """Comprador o backer canjeado."""

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=160, blank=True)
    country = models.CharField(max_length=2, blank=True)
    locale = models.CharField(max_length=8, blank=True, default="en")
    stripe_customer_id = models.CharField(max_length=64, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="license_customers",
    )
    is_joker = models.BooleanField(
        default=False,
        help_text="Acceso de administrador (licencia joker/comodin): acceso total a todos los productos y funciones.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["email"]
        verbose_name = "Cliente"
        verbose_name_plural = "Clientes"

    def __str__(self) -> str:
        return self.email


class Backer(models.Model):
    """Backer de Kickstarter, previo al canje de su recompensa."""

    PLEDGE_TIERS = [
        ("early_bird", "Early Bird"),
        ("starter", "Starter"),
        ("creative_bundle", "Creative Bundle"),
        ("pro", "Pro"),
        ("full_suite", "Full Suite"),
        ("studio_pro", "Studio Pro"),
        ("lifetime_studio", "Lifetime Studio"),
        ("partner", "Partner / Investor"),
    ]

    backer_number = models.CharField(max_length=32, unique=True)
    email = models.EmailField()
    name = models.CharField(max_length=160, blank=True)
    pledge_tier = models.CharField(max_length=32, choices=PLEDGE_TIERS)
    pledge_amount_eur = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    kickstarter_id = models.CharField(max_length=64, blank=True)
    redeemed_at = models.DateTimeField(null=True, blank=True)
    customer = models.ForeignKey(
        Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="backer_records"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["backer_number"]
        verbose_name = "Backer"
        verbose_name_plural = "Backers"

    def __str__(self) -> str:
        return f"{self.backer_number} ({self.pledge_tier})"
