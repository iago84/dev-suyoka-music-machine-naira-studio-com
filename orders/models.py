from __future__ import annotations

from django.db import models


class Order(models.Model):
    ORIGIN_STRIPE = "stripe"
    ORIGIN_KICKSTARTER = "kickstarter"
    ORIGIN_MANUAL = "manual"
    ORIGIN_CHOICES = [
        (ORIGIN_STRIPE, "Stripe"),
        (ORIGIN_KICKSTARTER, "Kickstarter"),
        (ORIGIN_MANUAL, "Manual"),
    ]

    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_REFUNDED = "refunded"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pendiente"),
        (STATUS_PAID, "Pagado"),
        (STATUS_REFUNDED, "Reembolsado"),
    ]

    customer = models.ForeignKey(
        "accounts.Customer", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders"
    )
    origin = models.CharField(max_length=16, choices=ORIGIN_CHOICES)
    external_id = models.CharField(max_length=128, blank=True, help_text="Stripe session / pledge id.")
    amount_eur = models.DecimalField(max_digits=9, decimal_places=2, default=0)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"

    def __str__(self) -> str:
        return f"Order {self.external_id or self.pk} ({self.status})"


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_lines")
    edition = models.ForeignKey(
        "catalog.Edition", null=True, blank=True, on_delete=models.SET_NULL, related_name="order_lines"
    )
    license = models.ForeignKey(
        "licensing.License", null=True, blank=True, on_delete=models.SET_NULL, related_name="order_lines"
    )
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Linea de pedido"
        verbose_name_plural = "Lineas de pedido"

    def __str__(self) -> str:
        return f"{self.order_id}: {self.product.slug} x{self.quantity}"
