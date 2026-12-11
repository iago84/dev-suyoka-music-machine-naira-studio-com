from __future__ import annotations

from django.db import models
from django.utils import timezone


class SigningKey(models.Model):
    """Par de claves Ed25519. La privada viaja cifrada; solo el servidor firma."""

    ALGORITHM_ED25519 = "ed25519"
    ALGORITHM_CHOICES = [(ALGORITHM_ED25519, "Ed25519")]

    key_id = models.CharField(max_length=32, unique=True)
    algorithm = models.CharField(
        max_length=16, choices=ALGORITHM_CHOICES, default=ALGORITHM_ED25519
    )
    public_key = models.TextField(help_text="Clave publica Ed25519 en base64url.")
    private_key = models.TextField(
        blank=True,
        help_text="Clave privada CIFRADA (solo servidor). Nunca se expone en claro.",
    )
    created_at = models.DateTimeField(default=timezone.now)
    rotated_at = models.DateTimeField(null=True, blank=True)
    active = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Signing key"
        verbose_name_plural = "Signing keys"

    def __str__(self) -> str:
        state = "activa" if self.active else "inactiva"
        return f"{self.key_id} ({state})"

    def save(self, *args, **kwargs):
        # Una sola clave activa a la vez.
        if self.active:
            SigningKey.objects.exclude(pk=self.pk).filter(active=True).update(
                active=False, rotated_at=timezone.now()
            )
        super().save(*args, **kwargs)
