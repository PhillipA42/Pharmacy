from django.db import transaction
from rest_framework import serializers

from .models import StockBatch, StockMovement


class StockBatchSerializer(serializers.ModelSerializer):
    """Serializer for medication stock batches."""

    medication_name = serializers.CharField(source="medication.name", read_only=True)
    medication_sku = serializers.CharField(source="medication.sku", read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = StockBatch
        fields = (
            "id",
            "medication",
            "medication_name",
            "medication_sku",
            "batch_number",
            "quantity",
            "reorder_level",
            "unit_cost",
            "expiry_date",
            "is_active",
            "is_expired",
            "is_low_stock",
            "received_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "medication_name",
            "medication_sku",
            "is_expired",
            "is_low_stock",
            "received_at",
            "updated_at",
        )

    @transaction.atomic
    def create(self, validated_data):
        batch = super().create(validated_data)
        if batch.quantity > 0:
            request = self.context.get("request")
            user = request.user if request and request.user.is_authenticated else None
            StockMovement.objects.create(
                batch=batch,
                movement_type=StockMovement.MovementType.RESTOCK,
                quantity_change=batch.quantity,
                reason="Initial batch receipt",
                performed_by=user,
            )
        return batch


class StockAdjustmentSerializer(serializers.Serializer):
    """Serializer for recording stock adjustments on an existing batch."""

    movement_type = serializers.ChoiceField(choices=StockMovement.MovementType.choices)
    quantity_change = serializers.IntegerField()
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate_quantity_change(self, value: int) -> int:
        if value == 0:
            raise serializers.ValidationError("quantity_change cannot be zero.")
        return value

    def validate(self, attrs):
        movement_type = attrs["movement_type"]
        change = attrs["quantity_change"]
        if movement_type in {StockMovement.MovementType.RESTOCK, StockMovement.MovementType.RETURN} and change < 0:
            raise serializers.ValidationError(
                {"quantity_change": f"{movement_type} must have a positive quantity_change."}
            )
        if movement_type in {StockMovement.MovementType.SALE, StockMovement.MovementType.EXPIRED} and change > 0:
            raise serializers.ValidationError(
                {"quantity_change": f"{movement_type} must have a negative quantity_change."}
            )
        return attrs


class StockMovementSerializer(serializers.ModelSerializer):
    """Serializer for read-only stock movement audit logs."""

    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    medication_id = serializers.IntegerField(source="batch.medication_id", read_only=True)
    medication_name = serializers.CharField(source="batch.medication.name", read_only=True)
    performed_by_email = serializers.EmailField(source="performed_by.email", read_only=True)

    class Meta:
        model = StockMovement
        fields = (
            "id",
            "batch",
            "batch_number",
            "medication_id",
            "medication_name",
            "movement_type",
            "quantity_change",
            "reason",
            "performed_by",
            "performed_by_email",
            "created_at",
        )
        read_only_fields = fields


class MedicationAvailabilitySerializer(serializers.Serializer):
    """Public stock availability summary for a medication."""

    medication_id = serializers.IntegerField()
    medication_name = serializers.CharField()
    available_quantity = serializers.IntegerField()
    in_stock = serializers.BooleanField()
