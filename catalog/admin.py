from django.contrib import admin

from .models import Category, Medication


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Medication)
class MedicationAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "generic_name",
        "category",
        "sku",
        "dosage_form",
        "strength",
        "unit_price",
        "requires_prescription",
        "is_active",
    )
    list_filter = ("category", "dosage_form", "requires_prescription", "is_active")
    search_fields = ("name", "generic_name", "sku", "manufacturer")
    prepopulated_fields = {"slug": ("name",)}
