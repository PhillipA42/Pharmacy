from rest_framework import serializers

from orders.models import Order

from .models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for retrieving workspace-scoped payment records."""

    order_number = serializers.CharField(source="order.order_number", read_only=True)
    customer_name = serializers.CharField(
        source="customer.full_name", read_only=True, allow_null=True
    )
    recorded_by_email = serializers.EmailField(
        source="recorded_by.email", read_only=True, allow_null=True
    )

    class Meta:
        model = Payment
        fields = (
            "id",
            "pharmacy",
            "order",
            "order_number",
            "customer",
            "customer_name",
            "recorded_by",
            "recorded_by_email",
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
    """Input serializer for initiating a payment on a pharmacy order."""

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


class MpesaAccountSetupSerializer(serializers.Serializer):
    environment = serializers.ChoiceField(
        choices=(("SANDBOX", "Sandbox"), ("PRODUCTION", "Production"))
    )
    shortcode = serializers.RegexField(r"^\d{5,12}$", max_length=12)
    transaction_type = serializers.ChoiceField(
        choices=(
            ("CustomerPayBillOnline", "PayBill"),
            ("CustomerBuyGoodsOnline", "Till / Buy Goods"),
        )
    )
    consumer_key = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False
    )
    consumer_secret = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False
    )
    passkey = serializers.CharField(
        write_only=True, required=False, allow_blank=True, trim_whitespace=False
    )

    def validate(self, attrs):
        account = self.context.get("account")
        for field in ("consumer_key", "consumer_secret", "passkey"):
            if not attrs.get(field) and not getattr(account, field, ""):
                raise serializers.ValidationError(
                    {field: "This credential is required to enable M-Pesa."}
                )
        return attrs
