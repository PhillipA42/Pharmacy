from django.contrib import admin

from .models import Delivery


@admin.register(Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = (
        "tracking_code",
        "pharmacy",
        "order",
        "driver",
        "status",
        "assigned_at",
        "dispatched_at",
        "delivered_at",
    )
    list_filter = ("pharmacy", "status", "created_at", "delivered_at")
    search_fields = (
        "tracking_code",
        "pharmacy__name",
        "order__order_number",
        "driver__email",
        "delivery_address",
    )
    readonly_fields = ("tracking_code", "assigned_at", "dispatched_at", "delivered_at", "created_at", "updated_at")
