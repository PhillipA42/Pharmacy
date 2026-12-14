from rest_framework import serializers

from catalog.models import Medication
from orders.models import Order
from payments.mpesa import mpesa_checkout_enabled
from payments.models import Payment
from pharmacies.models import Pharmacy
from prescriptions.models import Prescription


class PublicStoreSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.SlugField()
    currency = serializers.CharField()
    logo = serializers.ImageField(allow_null=True)
    banner = serializers.ImageField(allow_null=True)
    tagline = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)
    primary_color = serializers.CharField()
    accent_color = serializers.CharField()
    theme = serializers.ChoiceField(choices=Pharmacy.StorefrontTheme.choices)
    sections = serializers.DictField(child=serializers.BooleanField())
    details = serializers.DictField()
    email = serializers.EmailField(allow_blank=True)
    phone_number = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    county = serializers.CharField(allow_blank=True)
    license_number = serializers.CharField()
    accepts_delivery = serializers.BooleanField()
    accepts_pickup = serializers.BooleanField()
    accepts_prescriptions = serializers.BooleanField()
    mpesa_enabled = serializers.BooleanField()


class PublicStoreDirectorySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.SlugField()
    logo = serializers.ImageField(allow_null=True)
    tagline = serializers.CharField(allow_blank=True)
    city = serializers.CharField()
    county = serializers.CharField(allow_blank=True)


class PublicStorefrontSummarySerializer(serializers.Serializer):
    published_store_count = serializers.IntegerField()
    listed_product_count = serializers.IntegerField()
    cities_served = serializers.IntegerField()


class StoreProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    available_stock = serializers.IntegerField(read_only=True)
    orders_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Medication
        fields = (
            "id", "slug", "name", "brand_name", "generic_name", "sku",
            "dosage_form", "strength", "pack_size", "manufacturer",
            "description", "unit_price", "requires_prescription", "image",
            "category", "category_name", "available_stock",
            "orders_count",
        )
        read_only_fields = fields


class StoreOrderItemInputSerializer(serializers.Serializer):
    medication = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class StoreOrderCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=180)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone_number = serializers.CharField(max_length=20)
    fulfillment = serializers.ChoiceField(
        choices=[("PICKUP", "Pickup"), ("DELIVERY", "Delivery")]
    )
    delivery_address = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    prescription = serializers.PrimaryKeyRelatedField(
        queryset=Prescription.objects.all(), required=False, allow_null=True
    )
    payment_method = serializers.ChoiceField(
        choices=[
            (Payment.Method.CASH, "Cash on pickup"),
            (Payment.Method.CASH_ON_DELIVERY, "Cash on delivery"),
            (Payment.Method.MPESA, "M-Pesa"),
        ],
    )
    items = StoreOrderItemInputSerializer(many=True, min_length=1, max_length=30)

    def validate(self, attrs):
        request = self.context.get("request")
        pharmacy = self.context.get("pharmacy")
        if pharmacy is not None:
            if attrs["fulfillment"] == "DELIVERY" and not pharmacy.storefront_delivery_enabled:
                raise serializers.ValidationError({"fulfillment": "This pharmacy does not currently offer delivery."})
            if attrs["fulfillment"] == "PICKUP" and not pharmacy.storefront_pickup_enabled:
                raise serializers.ValidationError({"fulfillment": "This pharmacy does not currently offer pickup."})
        expected_method = (
            Payment.Method.CASH_ON_DELIVERY
            if attrs["fulfillment"] == "DELIVERY"
            else Payment.Method.CASH
        )
        if attrs["payment_method"] not in {expected_method, Payment.Method.MPESA}:
            raise serializers.ValidationError({
                "payment_method": "Choose cash on delivery, cash on pickup, or M-Pesa."
            })
        if attrs["payment_method"] == Payment.Method.MPESA:
            account = getattr(pharmacy, "mpesa_account", None)
            currency = (
                pharmacy.settings.get("currency", "KES")
                if isinstance(pharmacy.settings, dict)
                else "KES"
            )
            if not mpesa_checkout_enabled(account, currency):
                raise serializers.ValidationError({
                    "payment_method": "M-Pesa checkout is not enabled for this pharmacy yet."
                })
            from payments.mpesa import normalize_mpesa_phone

            attrs["phone_number"] = normalize_mpesa_phone(attrs["phone_number"])

        if attrs["fulfillment"] == "DELIVERY" and not attrs.get("delivery_address", "").strip():
            raise serializers.ValidationError({"delivery_address": "A delivery address is required."})

        prescription = attrs.get("prescription")
        if prescription is not None:
            if not request or not request.user.is_authenticated:
                raise serializers.ValidationError({"prescription": "Sign in to use an approved prescription."})
            if prescription.patient.account_id != request.user.id:
                raise serializers.ValidationError({"prescription": "This prescription is not linked to your account."})
        return attrs


class PublicOrderSerializer(serializers.Serializer):
    order_number = serializers.CharField()
    status = serializers.CharField()
    fulfillment = serializers.CharField()
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    payment_status = serializers.CharField()
    tracking_token = serializers.UUIDField()
    created_at = serializers.DateTimeField()
    payment_method = serializers.CharField(required=False, allow_blank=True)
    payment_message = serializers.CharField(required=False, allow_blank=True)


class OrderTrackingItemSerializer(serializers.Serializer):
    name = serializers.CharField()
    quantity = serializers.IntegerField()
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2)


class OrderTrackingSerializer(serializers.Serializer):
    pharmacy_name = serializers.CharField()
    order_number = serializers.CharField()
    status = serializers.CharField()
    fulfillment = serializers.CharField()
    currency = serializers.CharField(required=False, allow_blank=True)
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    payment_status = serializers.CharField(allow_blank=True)
    payment_method = serializers.CharField(required=False, allow_blank=True)
    payment_message = serializers.CharField(required=False, allow_blank=True)
    items = OrderTrackingItemSerializer(many=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class StoreCategorySerializer(serializers.Serializer):
    slug = serializers.SlugField()
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)


class PublicPrescriptionUploadSerializer(serializers.Serializer):
    document = serializers.FileField()
    doctor_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    clinic_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_document(self, value):
        from pathlib import Path
        from prescriptions.serializers import MAX_PRESCRIPTION_FILE_BYTES

        if value.size > MAX_PRESCRIPTION_FILE_BYTES:
            raise serializers.ValidationError("Prescription file size must not exceed 10 MB.")
        if Path(value.name).suffix.lower().lstrip(".") not in {"jpg", "jpeg", "png", "webp", "pdf"}:
            raise serializers.ValidationError("Upload a JPG, PNG, WEBP, or PDF file.")
        return value
