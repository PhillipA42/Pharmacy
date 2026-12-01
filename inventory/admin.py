from django.contrib import admin

from .models import StockBatch, StockMovement


@admin.register(StockBatch)
class StockBatchAdmin(admin.ModelAdmin):
    list_display = (
        "medication",
        "batch_number",
        "quantity",
        "reorder_level",
        "expiry_date",
        "is_active",
        "received_at",
    )
    list_filter = ("is_active", "expiry_date")
    search_fields = ("medication__name", "medication__sku", "batch_number")
    autocomplete_fields = ("medication",)


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "batch",
        "movement_type",
        "quantity_change",
        "performed_by",
        "created_at",
    )
    list_filter = ("movement_type", "created_at")
    search_fields = ("batch__batch_number", "batch__medication__name", "reason")
    readonly_fields = ("batch", "movement_type", "quantity_change", "reason", "performed_by", "created_at")
