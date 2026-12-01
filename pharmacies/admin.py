from django.contrib import admin

from .models import Pharmacy, PharmacyStaff


class PharmacyStaffInline(admin.TabularInline):
    model = PharmacyStaff
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(Pharmacy)
class PharmacyAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "license_number", "city", "status", "created_at")
    list_filter = ("status", "city", "county")
    search_fields = ("name", "license_number", "owner__email", "city", "phone_number")
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at", "updated_at")
    inlines = [PharmacyStaffInline]


@admin.register(PharmacyStaff)
class PharmacyStaffAdmin(admin.ModelAdmin):
    list_display = ("user", "pharmacy", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "pharmacy")
    search_fields = ("user__email", "pharmacy__name")
