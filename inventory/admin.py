from django.contrib import admin

from .models import (
    PurchaseOrder,
    PurchaseOrderItem,
    StockBatch,
    StockMovement,
    Supplier,
)


@admin.register(StockBatch)
class StockBatchAdmin(admin.ModelAdmin):
    list_display = (
        "medication",
        "pharmacy",
        "batch_number",
        "quantity",
        "reorder_level",
        "expiry_date",
        "is_active",
        "received_at",
    )
    list_filter = ("pharmacy", "is_active", "expiry_date")
    search_fields = ("medication__name", "medication__sku", "batch_number", "pharmacy__name")
    autocomplete_fields = ("medication",)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "batch",
        "pharmacy",
        "movement_type",
        "quantity_change",
        "performed_by",
        "created_at",
    )
    list_filter = ("pharmacy", "movement_type", "created_at")
    search_fields = ("batch__batch_number", "batch__medication__name", "reason")
    readonly_fields = (
        "pharmacy",
        "batch",
        "movement_type",
        "quantity_change",
        "reason",
        "performed_by",
        "created_at",
    )


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "pharmacy", "contact_person", "phone_number", "is_active")
    list_filter = ("pharmacy", "is_active")
    search_fields = ("name", "contact_person", "email", "phone_number", "pharmacy__name")


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 0
    autocomplete_fields = ("medication",)


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ("po_number", "pharmacy", "supplier", "status", "total_cost", "created_at")
    list_filter = ("pharmacy", "status", "created_at")
    search_fields = ("po_number", "supplier__name", "pharmacy__name")
    readonly_fields = ("po_number", "total_cost", "received_at", "created_at", "updated_at")
    inlines = [PurchaseOrderItemInline]
