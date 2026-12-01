from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import Pharmacy, PharmacyStaff

User = get_user_model()


class OwnerProvisionSerializer(serializers.Serializer):
    """Inline serializer for creating a new pharmacy owner account during provisioning."""

    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True,
        validators=[validate_password],
        style={"input_type": "password"},
    )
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
            "owner",
            "owner_email",
            "license_number",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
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
            "license_number",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
            "settings",
        )


class WorkspaceProfileUpdateSerializer(serializers.ModelSerializer):
    """Serializer for a pharmacy owner updating their workspace profile/settings."""

    class Meta:
        model = Pharmacy
        fields = (
            "name",
            "email",
            "phone_number",
            "address",
            "city",
            "county",
            "logo",
            "settings",
        )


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
