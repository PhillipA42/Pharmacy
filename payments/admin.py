from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_reference",
        "pharmacy",
        "order",
        "customer",
        "recorded_by",
        "amount",
        "method",
        "status",
        "paid_at",
        "created_at",
    )
    list_filter = ("pharmacy", "method", "status", "created_at")
    search_fields = (
        "transaction_reference",
        "order__order_number",
        "customer__full_name",
        "phone_number",
        "pharmacy__name",
    )
    readonly_fields = ("created_at", "updated_at")
