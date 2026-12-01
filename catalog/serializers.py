from rest_framework import serializers

from .models import Category, Medication


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for medication categories."""

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class MedicationSerializer(serializers.ModelSerializer):
    """Serializer for catalog medications and products."""

    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Medication
        fields = (
            "id",
            "category",
            "category_name",
            "name",
            "slug",
            "generic_name",
            "sku",
            "dosage_form",
            "strength",
            "manufacturer",
            "description",
            "unit_price",
            "requires_prescription",
            "image",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "category_name", "created_at", "updated_at")
