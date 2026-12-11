from django.contrib import admin

from .models import SigningKey


@admin.register(SigningKey)
class SigningKeyAdmin(admin.ModelAdmin):
    list_display = ("key_id", "algorithm", "active", "created_at", "rotated_at")
    list_filter = ("active", "algorithm")
    search_fields = ("key_id",)
    readonly_fields = ("created_at", "rotated_at")
    exclude = ("private_key",)
