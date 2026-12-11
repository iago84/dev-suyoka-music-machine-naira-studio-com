from django.contrib import admin

from .models import ChannelSubscription, Release


@admin.register(Release)
class ReleaseAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "version",
        "channel",
        "platform",
        "arch",
        "mandatory",
        "yanked",
        "released_at",
    )
    list_filter = ("channel", "platform", "mandatory", "yanked")
    search_fields = ("product__slug", "version")
    date_hierarchy = "released_at"


@admin.register(ChannelSubscription)
class ChannelSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("customer", "product", "channel", "created_at")
    list_filter = ("channel",)
