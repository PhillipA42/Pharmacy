from rest_framework import serializers

from catalog.models import Medication
from prescriptions.models import Prescription

from .models import Customer, Order, OrderItem


class CustomerSerializer(serializers.ModelSerializer):
    """Serializer for workspace-scoped pharmacy customers."""

    class Meta:
        model = Customer
        fields = (
            "id",
            "pharmacy",
            "full_name",
            "phone_number",
            "email",
            "address",
            "date_of_birth",
            "allergies",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "pharmacy", "created_at", "updated_at")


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
    """Input line item when creating a sale or order."""

    medication = serializers.PrimaryKeyRelatedField(queryset=Medication.objects.all())
    quantity = serializers.IntegerField(min_value=1)


class OrderSerializer(serializers.ModelSerializer):
    """Serializer for retrieving pharmacy orders/sales with line items."""

    customer_name = serializers.CharField(
        source="customer.full_name", read_only=True, allow_null=True
    )
    served_by_email = serializers.EmailField(
        source="served_by.email", read_only=True, allow_null=True
    )
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "pharmacy",
            "order_number",
            "customer",
            "customer_name",
            "served_by",
            "served_by_email",
            "prescription",
            "sale_type",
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
    """Input serializer for creating a pharmacy sale or delivery order."""

    customer = serializers.PrimaryKeyRelatedField(
        queryset=Customer.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    prescription = serializers.PrimaryKeyRelatedField(
        queryset=Prescription.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    sale_type = serializers.ChoiceField(
        choices=Order.SaleType.choices,
        default=Order.SaleType.COUNTER,
    )
    delivery_address = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
    delivery_phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    items = OrderItemInputSerializer(many=True, min_length=1)


class OrderStatusUpdateSerializer(serializers.Serializer):
    """Input serializer for updating an order's status."""

    status = serializers.ChoiceField(choices=Order.Status.choices)
