from django.contrib.auth import get_user_model
from rest_framework import serializers

from orders.models import Order

from .models import Delivery

User = get_user_model()


class DeliverySerializer(serializers.ModelSerializer):
    """Serializer for retrieving delivery details."""

    order_number = serializers.CharField(source="order.order_number", read_only=True)
    driver_email = serializers.EmailField(
        source="driver.email", read_only=True, allow_null=True
    )

    class Meta:
        model = Delivery
        fields = (
            "id",
            "pharmacy",
            "tracking_code",
            "order",
            "order_number",
            "driver",
            "driver_email",
            "status",
            "delivery_address",
            "recipient_phone",
            "delivery_notes",
            "assigned_at",
            "dispatched_at",
            "delivered_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class DeliveryCreateSerializer(serializers.Serializer):
    """Input serializer for creating a delivery for an order."""

    order = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all())
    driver = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
        default=None,
    )
    delivery_address = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
    recipient_phone = serializers.CharField(
        max_length=20, required=False, allow_blank=True, default=""
    )
    delivery_notes = serializers.CharField(required=False, allow_blank=True, default="")


class DeliveryAssignSerializer(serializers.Serializer):
    """Input serializer for assigning a driver to a delivery."""

    driver = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())


class DeliveryStatusUpdateSerializer(serializers.Serializer):
    """Input serializer for updating delivery status."""

    status = serializers.ChoiceField(choices=Delivery.Status.choices)
    delivery_notes = serializers.CharField(required=False, allow_blank=True, default="")
