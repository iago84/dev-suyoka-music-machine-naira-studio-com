from __future__ import annotations

from django.db import models

from accounts.models import Customer
from catalog.models import Edition, Product


class License(models.Model):
    ORIGIN_STRIPE = "stripe"
    ORIGIN_KICKSTARTER = "kickstarter"
    ORIGIN_MANUAL = "manual"
    ORIGIN_CHOICES = [
        (ORIGIN_STRIPE, "Stripe"),
        (ORIGIN_KICKSTARTER, "Kickstarter"),
        (ORIGIN_MANUAL, "Manual"),
    ]

    STATUS_ACTIVE = "active"
    STATUS_REVOKED = "revoked"
    STATUS_EXPIRED = "expired"
    STATUS_SUSPENDED = "suspended"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Activa"),
        (STATUS_REVOKED, "Revocada"),
        (STATUS_EXPIRED, "Expirada"),
        (STATUS_SUSPENDED, "Suspendida"),
    ]

    key = models.CharField(max_length=24, unique=True)
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="licenses")
    edition = models.ForeignKey(
        Edition, null=True, blank=True, on_delete=models.SET_NULL, related_name="licenses"
    )
    customer = models.ForeignKey(
        Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="licenses"
    )
    origin = models.CharField(max_length=16, choices=ORIGIN_CHOICES, default=ORIGIN_MANUAL)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    max_activations = models.PositiveIntegerField(default=3)
    updates_until = models.DateField(null=True, blank=True, help_text="null = updates de por vida.")
    issued_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issued_at"]
        verbose_name = "Licencia"
        verbose_name_plural = "Licencias"

    def __str__(self) -> str:
        return f"{self.key} [{self.product.slug}]"


class Entitlement(models.Model):
    """Respuesta consolidada que consume la app: 'que puedo hacer'."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="entitlements")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="entitlements")
    features = models.JSONField(default=list, blank=True)
    updates_until = models.DateField(null=True, blank=True)
    source_license = models.ForeignKey(
        License, null=True, blank=True, on_delete=models.SET_NULL, related_name="entitlements"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("customer", "product")]
        ordering = ["product__slug"]
        verbose_name = "Derecho (entitlement)"
        verbose_name_plural = "Derechos (entitlements)"

    def __str__(self) -> str:
        return f"{self.customer.email} · {self.product.slug}"


class Activation(models.Model):
    license = models.ForeignKey(License, on_delete=models.CASCADE, related_name="activations")
    machine_id = models.CharField(max_length=128)
    platform = models.CharField(max_length=16, blank=True)
    os = models.CharField(max_length=32, blank=True)
    app_version = models.CharField(max_length=32, blank=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    last_ip_hash = models.CharField(max_length=64, blank=True)
    revoked = models.BooleanField(default=False)

    class Meta:
        unique_together = [("license", "machine_id")]
        ordering = ["-last_seen"]
        verbose_name = "Activacion"
        verbose_name_plural = "Activaciones"

    def __str__(self) -> str:
        return f"{self.license.key} · {self.machine_id[:12]}"


class AuditEvent(models.Model):
    KIND_ACTIVATE = "activate"
    KIND_VALIDATE = "validate"
    KIND_DEACTIVATE = "deactivate"
    KIND_REVOKE = "revoke"
    KIND_REDEEM = "redeem"
    KIND_UPDATE_CHECK = "update_check"
    KIND_CHOICES = [
        (KIND_ACTIVATE, "Activar"),
        (KIND_VALIDATE, "Validar"),
        (KIND_DEACTIVATE, "Desactivar"),
        (KIND_REVOKE, "Revocar"),
        (KIND_REDEEM, "Canje"),
        (KIND_UPDATE_CHECK, "Comprobar update"),
    ]

    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    license = models.ForeignKey(
        License, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_events"
    )
    activation = models.ForeignKey(
        Activation, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_events"
    )
    at = models.DateTimeField(auto_now_add=True)
    meta = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-at"]
        verbose_name = "Evento de auditoria"
        verbose_name_plural = "Eventos de auditoria"

    def __str__(self) -> str:
        return f"{self.at:%Y-%m-%d %H:%M} {self.kind}"
