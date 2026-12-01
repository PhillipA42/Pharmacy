from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from pharmacies.tenant import validate_same_pharmacy

from .models import Category, Medication


def _get_serializer_pharmacy(serializer):
    request = serializer.context.get("request")
    if request is not None and getattr(request, "pharmacy", None) is not None:
        return request.pharmacy
    if serializer.instance is not None:
        return serializer.instance.pharmacy
    return None


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for workspace-scoped medication categories."""

    class Meta:
        model = Category
        fields = (
            "id",
            "pharmacy",
            "name",
            "slug",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "pharmacy", "created_at", "updated_at")

    def validate(self, attrs):
        pharmacy = _get_serializer_pharmacy(self)
        name = attrs.get("name")
        if pharmacy is not None and name:
            qs = Category.objects.filter(pharmacy=pharmacy, name__iexact=name)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"name": "A category with this name already exists in this pharmacy."}
                )
        return attrs


class MedicationSerializer(serializers.ModelSerializer):
    """Serializer for workspace-scoped catalog medications and products."""

    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Medication
        fields = (
            "id",
            "pharmacy",
            "category",
            "category_name",
            "name",
            "slug",
            "brand_name",
            "generic_name",
            "sku",
            "dosage_form",
            "strength",
            "pack_size",
            "manufacturer",
            "description",
            "unit_price",
            "requires_prescription",
            "image",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "pharmacy", "category_name", "created_at", "updated_at")

    def validate(self, attrs):
        pharmacy = _get_serializer_pharmacy(self)
        category = attrs.get("category")
        if pharmacy is not None and category is not None:
            try:
                validate_same_pharmacy(category, pharmacy, "category")
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.message_dict)

        sku = attrs.get("sku")
        if pharmacy is not None and sku:
            qs = Medication.objects.filter(pharmacy=pharmacy, sku=sku)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"sku": "A medication with this SKU already exists in this pharmacy."}
                )
        return attrs
