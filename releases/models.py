from __future__ import annotations

from django.db import models

from catalog.models import Product


class Release(models.Model):
    CHANNEL_STABLE = "stable"
    CHANNEL_BETA = "beta"
    CHANNEL_CHOICES = [(CHANNEL_STABLE, "Stable"), (CHANNEL_BETA, "Beta")]

    PLATFORM_WIN = "win"
    PLATFORM_MAC = "mac"
    PLATFORM_LINUX = "linux"
    PLATFORM_ANY = "any"
    PLATFORM_CHOICES = [
        (PLATFORM_WIN, "Windows"),
        (PLATFORM_MAC, "macOS"),
        (PLATFORM_LINUX, "Linux"),
        (PLATFORM_ANY, "Cualquiera"),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="releases")
    version = models.CharField(max_length=32, help_text="Semver MAJOR.MINOR.PATCH")
    channel = models.CharField(max_length=16, choices=CHANNEL_CHOICES, default=CHANNEL_STABLE)
    platform = models.CharField(max_length=8, choices=PLATFORM_CHOICES, default=PLATFORM_ANY)
    arch = models.CharField(max_length=16, default="x64")
    download_url = models.URLField(max_length=500)
    sha256 = models.CharField(max_length=64)
    size_bytes = models.BigIntegerField(default=0)
    kind = models.CharField(max_length=24, blank=True, help_text="nsis | dmg | AppImage | portable")
    changelog_md = models.TextField(blank=True)
    mandatory = models.BooleanField(default=False)
    min_supported_version = models.CharField(max_length=32, blank=True)
    released_at = models.DateTimeField()
    yanked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("product", "version", "channel", "platform", "arch")]
        ordering = ["-released_at"]
        verbose_name = "Release"
        verbose_name_plural = "Releases"

    def __str__(self) -> str:
        return f"{self.product.slug} {self.version} ({self.channel}/{self.platform})"


class ChannelSubscription(models.Model):
    customer = models.ForeignKey(
        "accounts.Customer", on_delete=models.CASCADE, related_name="channel_subscriptions"
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="subscriptions")
    channel = models.CharField(max_length=16, choices=Release.CHANNEL_CHOICES, default="stable")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("customer", "product", "channel")]
        verbose_name = "Suscripcion a canal"
        verbose_name_plural = "Suscripciones a canal"
