from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from catalog.models import Medication
from pharmacies.tenant import validate_same_pharmacy

from .models import (
    PurchaseOrder,
    PurchaseOrderItem,
    StockBatch,
    StockMovement,
    Supplier,
)


def _get_serializer_pharmacy(serializer):
    request = serializer.context.get("request")
    if request is not None and getattr(request, "pharmacy", None) is not None:
        return request.pharmacy
    if serializer.instance is not None:
        return serializer.instance.pharmacy
    return None


class StockBatchSerializer(serializers.ModelSerializer):
    """Serializer for workspace-scoped medication stock batches."""

    medication_name = serializers.CharField(source="medication.name", read_only=True)
    medication_sku = serializers.CharField(source="medication.sku", read_only=True)
    is_expired = serializers.BooleanField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = StockBatch
        fields = (
            "id",
            "pharmacy",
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
            "pharmacy",
            "medication_name",
            "medication_sku",
            "is_expired",
            "is_low_stock",
            "received_at",
            "updated_at",
        )

    def validate(self, attrs):
        pharmacy = _get_serializer_pharmacy(self)
        medication = attrs.get("medication") or getattr(self.instance, "medication", None)
        batch_number = attrs.get("batch_number") or getattr(
            self.instance, "batch_number", None
        )

        if pharmacy is not None and medication is not None:
            try:
                validate_same_pharmacy(medication, pharmacy, "medication")
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.message_dict)

        if medication is not None and batch_number:
            qs = StockBatch.objects.filter(medication=medication, batch_number=batch_number)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"batch_number": "This batch_number already exists for this medication."}
                )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        batch = super().create(validated_data)
        if batch.quantity > 0:
            request = self.context.get("request")
            user = request.user if request and request.user.is_authenticated else None
            StockMovement.objects.create(
                pharmacy=batch.pharmacy,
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
        if (
            movement_type
            in {
                StockMovement.MovementType.RESTOCK,
                StockMovement.MovementType.PURCHASE,
                StockMovement.MovementType.RETURN,
            }
            and change < 0
        ):
            raise serializers.ValidationError(
                {"quantity_change": f"{movement_type} must have a positive quantity_change."}
            )
        if (
            movement_type
            in {StockMovement.MovementType.SALE, StockMovement.MovementType.EXPIRED}
            and change > 0
        ):
            raise serializers.ValidationError(
                {"quantity_change": f"{movement_type} must have a negative quantity_change."}
            )
        return attrs


class StockMovementSerializer(serializers.ModelSerializer):
    """Serializer for read-only workspace stock movement audit logs."""

    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    medication_id = serializers.IntegerField(source="batch.medication_id", read_only=True)
    medication_name = serializers.CharField(source="batch.medication.name", read_only=True)
    performed_by_email = serializers.EmailField(
        source="performed_by.email", read_only=True, allow_null=True
    )

    class Meta:
        model = StockMovement
        fields = (
            "id",
            "pharmacy",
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
    """Workspace-scoped stock availability summary for a medication."""

    medication_id = serializers.IntegerField()
    medication_name = serializers.CharField()
    available_quantity = serializers.IntegerField()
    in_stock = serializers.BooleanField()


class SupplierSerializer(serializers.ModelSerializer):
    """Serializer for pharmacy-scoped medicine suppliers."""

    class Meta:
        model = Supplier
        fields = (
            "id",
            "pharmacy",
            "name",
            "contact_person",
            "email",
            "phone_number",
            "address",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "pharmacy", "created_at", "updated_at")

    def validate(self, attrs):
        pharmacy = _get_serializer_pharmacy(self)
        name = attrs.get("name")
        if pharmacy is not None and name:
            qs = Supplier.objects.filter(pharmacy=pharmacy, name__iexact=name)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"name": "A supplier with this name already exists in this pharmacy."}
                )
        return attrs


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    """Read serializer for purchase order line items."""

    medication_name = serializers.CharField(source="medication.name", read_only=True)
    medication_sku = serializers.CharField(source="medication.sku", read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = (
            "id",
            "medication",
            "medication_name",
            "medication_sku",
            "quantity",
            "unit_cost",
            "line_total",
            "batch_number",
            "expiry_date",
        )
        read_only_fields = fields


class PurchaseOrderItemInputSerializer(serializers.Serializer):
    """Input line item for creating a purchase order."""

    medication = serializers.PrimaryKeyRelatedField(queryset=Medication.objects.all())
    quantity = serializers.IntegerField(min_value=1)
    unit_cost = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )
    batch_number = serializers.CharField(
        max_length=80, required=False, allow_blank=True, default=""
    )
    expiry_date = serializers.DateField(required=False, allow_null=True, default=None)


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """Read serializer for supplier purchase orders."""

    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    created_by_email = serializers.EmailField(
        source="created_by.email", read_only=True, allow_null=True
    )
    received_by_email = serializers.EmailField(
        source="received_by.email", read_only=True, allow_null=True
    )
    items = PurchaseOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "pharmacy",
            "po_number",
            "supplier",
            "supplier_name",
            "status",
            "ordered_at",
            "expected_date",
            "received_at",
            "notes",
            "total_cost",
            "created_by",
            "created_by_email",
            "received_by",
            "received_by_email",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PurchaseOrderCreateSerializer(serializers.Serializer):
    """Input serializer for creating a purchase order."""

    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.all())
    status = serializers.ChoiceField(
        choices=[
            (PurchaseOrder.Status.DRAFT, "Draft"),
            (PurchaseOrder.Status.ORDERED, "Ordered"),
        ],
        default=PurchaseOrder.Status.ORDERED,
    )
    expected_date = serializers.DateField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    items = PurchaseOrderItemInputSerializer(many=True, min_length=1)


class PurchaseOrderReceiveItemSerializer(serializers.Serializer):
    """Batch and expiry details when receiving a purchase order item."""

    medication = serializers.PrimaryKeyRelatedField(queryset=Medication.objects.all())
    batch_number = serializers.CharField(max_length=80)
    expiry_date = serializers.DateField()


class PurchaseOrderReceiveSerializer(serializers.Serializer):
    """Input serializer for receiving a purchase order into stock batches."""

    item_batches = PurchaseOrderReceiveItemSerializer(many=True, required=False)
