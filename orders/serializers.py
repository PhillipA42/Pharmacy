from rest_framework import serializers

from catalog.models import Medication
from prescriptions.models import Prescription

from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    """Read-only representation of an order line item."""

    medication_name = serializers.CharField(source="medication.name", read_only=True)
    medication_sku = serializers.CharField(source="medication.sku", read_only=True)

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "medication",
            "medication_name",
            "medication_sku",
            "quantity",
            "unit_price",
            "line_total",
        )
        read_only_fields = fields


class OrderItemInputSerializer(serializers.Serializer):
    """Input line item when placing a new order."""

    medication = serializers.PrimaryKeyRelatedField(queryset=Medication.objects.all())
    quantity = serializers.IntegerField(min_value=1)


class OrderSerializer(serializers.ModelSerializer):
    """Serializer for retrieving orders with line items."""

    customer_email = serializers.EmailField(source="customer.email", read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "customer",
            "customer_email",
            "prescription",
            "status",
            "delivery_address",
            "delivery_phone",
            "notes",
            "total_amount",
            "stock_deducted",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class OrderCreateSerializer(serializers.Serializer):
    """Input serializer for creating an order."""

    prescription = serializers.PrimaryKeyRelatedField(
        queryset=Prescription.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    delivery_address = serializers.CharField(max_length=255)
    delivery_phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    items = OrderItemInputSerializer(many=True, min_length=1)


class OrderStatusUpdateSerializer(serializers.Serializer):
    """Input serializer for updating an order's status."""

    status = serializers.ChoiceField(choices=Order.Status.choices)
