from django.contrib import admin

from .models import Order, OrderLine


class OrderLineInline(admin.TabularInline):
    model = OrderLine
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("external_id", "customer", "origin", "amount_eur", "status", "created_at")
    list_filter = ("origin", "status")
    search_fields = ("external_id", "customer__email")
    inlines = [OrderLineInline]


@admin.register(OrderLine)
class OrderLineAdmin(admin.ModelAdmin):
    list_display = ("order", "product", "edition", "quantity", "license")
    list_filter = ("product",)
