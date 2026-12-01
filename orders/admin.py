from django.contrib import admin

from .models import Customer, Order, OrderItem


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "pharmacy", "phone_number", "email", "is_active", "created_at")
    list_filter = ("pharmacy", "is_active")
    search_fields = ("full_name", "phone_number", "email", "pharmacy__name")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("medication", "quantity", "unit_price", "line_total")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "pharmacy",
        "customer",
        "served_by",
        "sale_type",
        "status",
        "total_amount",
        "stock_deducted",
        "created_at",
    )
    list_filter = ("pharmacy", "sale_type", "status", "stock_deducted", "created_at")
    search_fields = (
        "order_number",
        "customer__full_name",
        "served_by__email",
        "delivery_address",
        "delivery_phone",
    )
    readonly_fields = ("order_number", "total_amount", "stock_deducted", "created_at", "updated_at")
    inlines = [OrderItemInline]
