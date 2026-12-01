from django.contrib import admin

from .models import Prescription, PrescriptionItem


class PrescriptionItemInline(admin.TabularInline):
    model = PrescriptionItem
    extra = 1
    autocomplete_fields = ("medication",)


@admin.register(Prescription)
class PrescriptionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "pharmacy",
        "patient",
        "doctor_name",
        "status",
        "reviewed_by",
        "valid_until",
        "created_at",
    )
    list_filter = ("pharmacy", "status", "created_at", "valid_until")
    search_fields = (
        "pharmacy__name",
        "patient__email",
        "patient__full_name",
        "doctor_name",
        "clinic_name",
        "review_notes",
    )
    readonly_fields = ("reviewed_at", "created_at", "updated_at")
    inlines = [PrescriptionItemInline]
