from django.contrib import admin

from .models import Category, Medication


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "pharmacy", "slug", "is_active", "created_at")
    list_filter = ("pharmacy", "is_active")
    search_fields = ("name", "description", "pharmacy__name")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "pharmacy",
        "generic_name",
        "category",
        "sku",
        "dosage_form",
        "strength",
        "pack_size",
        "unit_price",
        "requires_prescription",
        "is_active",
    )
    list_filter = ("pharmacy", "category", "dosage_form", "requires_prescription", "is_active")
    search_fields = ("name", "brand_name", "generic_name", "sku", "manufacturer", "pharmacy__name")
    prepopulated_fields = {"slug": ("name",)}
