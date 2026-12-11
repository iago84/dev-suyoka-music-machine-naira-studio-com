from django.contrib import admin

from .models import Activation, AuditEvent, Entitlement, License


class ActivationInline(admin.TabularInline):
    model = Activation
    extra = 0
    readonly_fields = ("first_seen", "last_seen")


@admin.register(License)
class LicenseAdmin(admin.ModelAdmin):
    list_display = ("key", "product", "edition", "customer", "origin", "status", "updates_until", "issued_at")
    list_filter = ("status", "origin", "product")
    search_fields = ("key", "customer__email")
    readonly_fields = ("issued_at",)
    inlines = [ActivationInline]


@admin.register(Entitlement)
class EntitlementAdmin(admin.ModelAdmin):
    list_display = ("customer", "product", "updates_until", "created_at")
    search_fields = ("customer__email", "product__slug")
    list_filter = ("product",)


@admin.register(Activation)
class ActivationAdmin(admin.ModelAdmin):
    list_display = ("license", "machine_id", "platform", "app_version", "last_seen", "revoked")
    list_filter = ("platform", "revoked")
    search_fields = ("license__key", "machine_id")


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("at", "kind", "license", "activation")
    list_filter = ("kind",)
    search_fields = ("license__key",)
    readonly_fields = ("kind", "license", "activation", "at", "meta")
