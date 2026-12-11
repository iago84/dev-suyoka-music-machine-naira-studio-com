from django.contrib import admin

from .models import Backer, Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("email", "name", "country", "locale", "created_at")
    search_fields = ("email", "name", "stripe_customer_id")
    list_filter = ("country", "locale")


@admin.register(Backer)
class BackerAdmin(admin.ModelAdmin):
    list_display = ("backer_number", "email", "name", "pledge_tier", "pledge_amount_eur", "redeemed_at")
    list_filter = ("pledge_tier",)
    search_fields = ("backer_number", "email", "name", "kickstarter_id")
    readonly_fields = ("created_at",)
