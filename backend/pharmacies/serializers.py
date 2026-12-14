from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Pharmacy, PharmacyStaff

User = get_user_model()


class OwnerProvisionSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[validate_password])
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value


class PharmacySerializer(serializers.ModelSerializer):
    """Full pharmacy workspace serializer for platform admins and owners."""

    owner_email = serializers.EmailField(source="owner.email", read_only=True, allow_null=True)
    staff_count = serializers.SerializerMethodField()

    class Meta:
        model = Pharmacy
        fields = (
            "id",
            "name",
            "slug",
            "custom_domain",
            "owner",
            "owner_email",
            "license_number",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
            "storefront_enabled",
            "storefront_delivery_enabled",
            "storefront_pickup_enabled",
            "storefront_tagline",
            "storefront_description",
            "storefront_primary_color",
            "storefront_accent_color",
            "storefront_banner",
            "status",
            "status_reason",
            "settings",
            "staff_count",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "slug",
            "custom_domain",
            "owner",
            "owner_email",
            "status",
            "status_reason",
            "staff_count",
            "created_by",
            "created_at",
            "updated_at",
        )

    def get_staff_count(self, obj) -> int:
        return obj.staff_members.filter(is_active=True).count()


class PlatformPharmacyCreateSerializer(serializers.ModelSerializer):
    """Platform-admin serializer to provision a pharmacy and optionally its owner."""

    owner_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
        write_only=True,
    )
    owner_details = OwnerProvisionSerializer(required=False, write_only=True)

    class Meta:
        model = Pharmacy
        fields = (
            "name",
            "license_number",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
            "storefront_enabled",
            "storefront_delivery_enabled",
            "storefront_pickup_enabled",
            "storefront_tagline",
            "storefront_description",
            "storefront_primary_color",
            "storefront_accent_color",
            "storefront_banner",
            "status",
            "settings",
            "owner_id",
            "owner_details",
        )

    def validate(self, attrs):
        if attrs.get("owner_id") and attrs.get("owner_details"):
            raise serializers.ValidationError(
                "Provide either owner_id or owner_details, not both."
            )
        return attrs


class PlatformPharmacyUpdateSerializer(serializers.ModelSerializer):
    """Platform-admin serializer for editing pharmacy workspace metadata."""

    class Meta:
        model = Pharmacy
        fields = (
            "name",
            "custom_domain",
            "license_number",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
            "storefront_enabled",
            "storefront_delivery_enabled",
            "storefront_pickup_enabled",
            "storefront_tagline",
            "storefront_description",
            "storefront_primary_color",
            "storefront_accent_color",
            "storefront_banner",
            "settings",
        )


class WorkspaceProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for a pharmacy owner updating their workspace profile/settings."""

    class Meta:
        model = Pharmacy
        fields = (
            "name",
            "slug",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
            "storefront_enabled",
            "storefront_delivery_enabled",
            "storefront_pickup_enabled",
            "storefront_tagline",
            "storefront_description",
            "storefront_primary_color",
            "storefront_accent_color",
            "storefront_banner",
            "settings",
        )

    def validate_slug(self, value):
        normalized = value.strip().lower()
        queryset = Pharmacy.objects.filter(slug__iexact=normalized)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("This storefront address is already in use.")
        return normalized


class OwnerPharmacyCreateSerializer(serializers.ModelSerializer):
    """Create the first pharmacy workspace for an authenticated owner account."""

    storefront_theme = serializers.ChoiceField(
        choices=Pharmacy.StorefrontTheme.choices,
        required=False,
        default=Pharmacy.StorefrontTheme.PROFESSIONAL,
        write_only=True,
    )

    class Meta:
        model = Pharmacy
        fields = (
            "id", "name", "slug", "status", "license_number", "email", "phone_number", "address", "city", "county",
            "storefront_tagline", "storefront_description", "storefront_primary_color",
            "storefront_accent_color", "storefront_delivery_enabled", "storefront_pickup_enabled",
            "storefront_theme",
        )
        read_only_fields = ("id", "slug", "status")

    def validate(self, attrs):
        if self.context["request"].user.role != User.Role.WORKSPACE_USER:
            raise serializers.ValidationError("Only pharmacy owner accounts can register a pharmacy.")
        if not self.context["request"].user.is_active:
            raise serializers.ValidationError("This account is inactive.")
        return attrs

    def create(self, validated_data):
        from .services import provision_pharmacy

        request = self.context["request"]
        theme = validated_data.pop("storefront_theme")
        validated_data["settings"] = {
            "storefront_theme": theme,
            "storefront_sections": {
                "categories": True,
                "services": True,
                "featured": True,
                "promotion": True,
                "bestsellers": True,
                "benefits": True,
                "brands": True,
                "editorial": True,
            },
        }
        try:
            return provision_pharmacy(
                created_by=request.user,
                owner_user=request.user,
                **validated_data,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc


class PharmacyStatusReasonSerializer(serializers.Serializer):
    """Input serializer for suspending or deactivating a pharmacy workspace."""

    reason = serializers.CharField(required=True, allow_blank=False)


class AssignOwnerSerializer(serializers.Serializer):
    """Input serializer for assigning a pharmacy owner."""

    owner = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())


class WorkspaceMembershipSerializer(serializers.ModelSerializer):
    """Summary of an authorized workspace membership for the authenticated user."""

    pharmacy_id = serializers.IntegerField(source="pharmacy.id", read_only=True)
    pharmacy_name = serializers.CharField(source="pharmacy.name", read_only=True)
    pharmacy_slug = serializers.CharField(source="pharmacy.slug", read_only=True)
    status = serializers.CharField(source="pharmacy.status", read_only=True)

    class Meta:
        model = PharmacyStaff
        fields = ("pharmacy_id", "pharmacy_name", "pharmacy_slug", "role", "status")
        read_only_fields = fields


class PlatformAnalyticsSerializer(serializers.Serializer):
    """System-wide statistics for the platform owner."""

    total_pharmacies = serializers.IntegerField()
    active_pharmacies = serializers.IntegerField()
    suspended_pharmacies = serializers.IntegerField()
    deactivated_pharmacies = serializers.IntegerField()
    total_users = serializers.IntegerField()
    total_workspace_staff = serializers.IntegerField()
    total_customers = serializers.IntegerField()
    total_sales = serializers.IntegerField()
    completed_payments = serializers.IntegerField()
    gross_revenue = serializers.DecimalField(max_digits=16, decimal_places=2)
    total_prescriptions = serializers.IntegerField()
    total_deliveries = serializers.IntegerField()


class PharmacyUsageSerializer(serializers.Serializer):
    """Platform-level usage snapshot for one pharmacy workspace."""

    pharmacy_id = serializers.IntegerField()
    pharmacy_name = serializers.CharField()
    status = serializers.ChoiceField(choices=Pharmacy.Status.choices)
    created_at = serializers.DateTimeField()
    staff_count = serializers.IntegerField()
    active_staff_count = serializers.IntegerField()
    customer_count = serializers.IntegerField()
    active_customer_count = serializers.IntegerField()
    medication_count = serializers.IntegerField()
    stock_batch_count = serializers.IntegerField()
    available_stock_units = serializers.IntegerField()
    supplier_count = serializers.IntegerField()
    purchase_order_count = serializers.IntegerField()
    sales_count = serializers.IntegerField()
    payment_count = serializers.IntegerField()
    completed_payment_count = serializers.IntegerField()
    gross_revenue = serializers.DecimalField(max_digits=16, decimal_places=2)
    prescription_count = serializers.IntegerField()
    delivery_count = serializers.IntegerField()
    last_activity_at = serializers.DateTimeField(allow_null=True)


class PharmacyActivitySerializer(serializers.Serializer):
    """Safe, non-clinical summary of recent workspace record activity."""

    timestamp = serializers.DateTimeField()
    event_type = serializers.ChoiceField(
        choices=(
            "SALE",
            "PAYMENT",
            "PURCHASE_ORDER",
            "DELIVERY",
            "PRESCRIPTION",
            "STOCK",
            "STAFF",
            "WORKSPACE",
        )
    )
    description = serializers.CharField()
    actor_email = serializers.EmailField(allow_blank=True)
    reference = serializers.CharField(allow_blank=True)


class PharmacyActivityQuerySerializer(serializers.Serializer):
    limit = serializers.IntegerField(min_value=1, max_value=100, default=20)


class WorkspaceReportQuerySerializer(serializers.Serializer):
    days = serializers.ChoiceField(choices=(7, 30, 90), default=30)


class WorkspaceReportSerializer(serializers.Serializer):
    pharmacy_id = serializers.IntegerField()
    pharmacy_name = serializers.CharField()
    period_days = serializers.IntegerField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    order_count = serializers.IntegerField()
    completed_order_count = serializers.IntegerField()
    pending_order_count = serializers.IntegerField()
    paid_revenue = serializers.DecimalField(max_digits=16, decimal_places=2)
    paid_payment_count = serializers.IntegerField()
    customer_count = serializers.IntegerField()
    low_stock_batch_count = serializers.IntegerField()
    expiring_batch_count = serializers.IntegerField()
    daily_revenue = serializers.ListField(child=serializers.DictField())
    best_sellers = serializers.ListField(child=serializers.DictField())


STAFF_ASSIGNABLE_ROLES = [
    (PharmacyStaff.Role.PHARMACIST, "Pharmacist"),
    (PharmacyStaff.Role.CASHIER, "Cashier"),
    (PharmacyStaff.Role.INVENTORY_MANAGER, "Inventory Manager"),
    (PharmacyStaff.Role.ASSISTANT, "Pharmacy Assistant"),
    (PharmacyStaff.Role.DELIVERY_DRIVER, "Delivery Driver"),
]


class PharmacyStaffSerializer(serializers.ModelSerializer):
    """Read serializer for staff members within a pharmacy workspace."""

    email = serializers.EmailField(source="user.email", read_only=True)
    first_name = serializers.CharField(source="user.first_name", read_only=True)
    last_name = serializers.CharField(source="user.last_name", read_only=True)
    phone_number = serializers.CharField(source="user.phone_number", read_only=True)

    class Meta:
        model = PharmacyStaff
        fields = (
            "id",
            "pharmacy",
            "user",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "role",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class PharmacyStaffCreateSerializer(serializers.Serializer):
    """Serializer for a pharmacy owner adding staff to their workspace."""

    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        validators=[validate_password],
        style={"input_type": "password"},
    )
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(choices=STAFF_ASSIGNABLE_ROLES)


class PharmacyStaffUpdateSerializer(serializers.Serializer):
    """Serializer for a pharmacy owner updating a staff member's role or status."""

    role = serializers.ChoiceField(choices=STAFF_ASSIGNABLE_ROLES, required=False)
    is_active = serializers.BooleanField(required=False)
