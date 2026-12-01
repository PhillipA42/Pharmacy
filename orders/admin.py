from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("medication", "quantity", "unit_price", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "customer",
        "status",
        "total_amount",
        "stock_deducted",
        "created_at",
    )
    list_filter = ("status", "stock_deducted", "created_at")
    search_fields = ("order_number", "customer__email", "delivery_address", "delivery_phone")
    readonly_fields = ("order_number", "total_amount", "stock_deducted", "created_at", "updated_at")
    inlines = [OrderItemInline]
