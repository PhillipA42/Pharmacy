from rest_framework import serializers

from orders.models import Order

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for retrieving payment records."""

    order_number = serializers.CharField(source="order.order_number", read_only=True)
    customer_email = serializers.EmailField(source="customer.email", read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id",
            "order",
            "order_number",
            "customer",
            "customer_email",
            "amount",
            "method",
            "status",
            "transaction_reference",
            "phone_number",
            "provider_payload",
            "paid_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PaymentInitiateSerializer(serializers.Serializer):
    """Input serializer for initiating a payment on an order."""

    order = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all())
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    phone_number = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )


class PaymentConfirmSerializer(serializers.Serializer):
    """Input serializer for confirming a pending payment."""

    transaction_reference = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )
    provider_payload = serializers.JSONField(required=False)


class PaymentPayloadSerializer(serializers.Serializer):
    """Optional gateway payload for failing or refunding a payment."""

    provider_payload = serializers.JSONField(required=False)
