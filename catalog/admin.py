from django.contrib import admin

from .models import Edition, Product


class EditionInline(admin.TabularInline):
    model = Edition
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "platform", "category", "is_active")
    list_filter = ("platform", "is_active")
    search_fields = ("slug", "name")
    inlines = [EditionInline]


@admin.register(Edition)
class EditionAdmin(admin.ModelAdmin):
    list_display = ("product", "code", "name", "updates_months", "price_eur")
    list_filter = ("code",)
    search_fields = ("product__slug", "name")
