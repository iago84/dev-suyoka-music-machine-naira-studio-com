from __future__ import annotations

from django.db import models


class Product(models.Model):
    """Una app o modulo del ecosistema NAIRA."""

    PLATFORM_ELECTRON = "electron"
    PLATFORM_PYQT6 = "pyqt6"
    PLATFORM_WEB = "web"
    PLATFORM_API = "api"
    PLATFORM_NATIVE = "native"
    PLATFORM_CHOICES = [
        (PLATFORM_ELECTRON, "Electron (JS)"),
        (PLATFORM_PYQT6, "PyQt6 (Python)"),
        (PLATFORM_WEB, "Web"),
        (PLATFORM_API, "API"),
        (PLATFORM_NATIVE, "Nativo (C++/JUCE)"),
    ]

    slug = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=120)
    platform = models.CharField(max_length=16, choices=PLATFORM_CHOICES)
    category = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slug"]
        verbose_name = "Producto"
        verbose_name_plural = "Productos"

    def __str__(self) -> str:
        return f"{self.name} [{self.slug}]"


class Edition(models.Model):
    """Plan de venta de un producto (free, perpetual, suscripcion, backer...)."""

    CODE_FREE = "free"
    CODE_TRIAL = "trial"
    CODE_PERPETUAL = "perpetual"
    CODE_SUB_MONTHLY = "subscription_monthly"
    CODE_SUB_YEARLY = "subscription_yearly"
    CODE_BACKER_BUNDLE = "backer_bundle"
    CODE_JOKER = "joker"
    CODE_CHOICES = [
        (CODE_FREE, "Free"),
        (CODE_TRIAL, "Trial"),
        (CODE_PERPETUAL, "Perpetual"),
        (CODE_SUB_MONTHLY, "Suscripcion mensual"),
        (CODE_SUB_YEARLY, "Suscripcion anual"),
        (CODE_BACKER_BUNDLE, "Bundle backer"),
        (CODE_JOKER, "Joker / Administrador"),
    ]

    product = models.ForeignKey(Product, related_name="editions", on_delete=models.CASCADE)
    code = models.CharField(max_length=32, choices=CODE_CHOICES)
    name = models.CharField(max_length=120)
    features = models.JSONField(default=list, blank=True, help_text="Lista de features habilitadas.")
    # 0 = solo bugfixes; null = updates de por vida.
    updates_months = models.PositiveIntegerField(null=True, blank=True)
    price_eur = models.DecimalField(max_digits=8, decimal_places=2, default=0)

    class Meta:
        ordering = ["product__slug", "code"]
        unique_together = [("product", "code")]
        verbose_name = "Edicion"
        verbose_name_plural = "Ediciones"

    def __str__(self) -> str:
        return f"{self.product.slug}:{self.code}"
