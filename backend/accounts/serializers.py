from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User
from .permissions import is_platform_admin


def serialize_user_workspaces(user) -> list[dict]:
    """Return active pharmacy workspace memberships for a user."""
    memberships = (
        user.pharmacy_memberships.select_related("pharmacy")
        .filter(is_active=True, pharmacy__status="ACTIVE")
        .order_by("pharmacy__name")
    )
    return [
        {
            "pharmacy_id": m.pharmacy_id,
            "pharmacy_name": m.pharmacy.name,
            "pharmacy_slug": m.pharmacy.slug,
            "role": m.role,
            "status": m.pharmacy.status,
        }
        for m in memberships
    ]


class SaaSTokenObtainPairSerializer(TokenObtainPairSerializer):
    """JWT login serializer that includes platform flag and authorized workspaces."""

    def validate(self, attrs):
        data = super().validate(attrs)
        user = self.user
        workspaces = serialize_user_workspaces(user)

        if not is_platform_admin(user) and user.role == User.Role.WORKSPACE_USER and not workspaces:
            has_any = user.pharmacy_memberships.filter(is_active=True).exists()
            if has_any:
                raise AuthenticationFailed("Your pharmacy workspace is currently suspended or deactivated.")

        data["user"] = {
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "role": user.role,
            "is_platform_admin": is_platform_admin(user),
        }
        data["workspaces"] = workspaces
        return data


class CustomerTokenObtainPairSerializer(SaaSTokenObtainPairSerializer):
    """Ensure customer logins do not expose workspace claims from staff memberships."""

    def validate(self, attrs):
        data = super().validate(attrs)
        if self.user.role != User.Role.CUSTOMER:
            raise AuthenticationFailed("This sign-in endpoint is for customer accounts.")
        data["workspaces"] = []
        return data


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for customer registration."""

    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
        style={"input_type": "password"},
    )

    class Meta:
        model = User
        fields = ("id", "email", "password", "first_name", "last_name", "phone_number", "role")
        read_only_fields = ("id", "role")

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(
            password=password,
            role=User.Role.CUSTOMER,
            **validated_data,
        )


class PharmacyOwnerAccountSerializer(RegisterSerializer):
    """Create a pharmacy owner platform account before pharmacy setup."""

    class Meta(RegisterSerializer.Meta):
        fields = ("id", "email", "password", "first_name", "last_name", "phone_number")

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(
            password=password,
            role=User.Role.WORKSPACE_USER,
            **validated_data,
        )


class UserSerializer(serializers.ModelSerializer):
    """Serializer for viewing and updating the authenticated user's profile."""

    email = serializers.EmailField(required=False)
    current_password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)
    is_platform_admin = serializers.SerializerMethodField()
    workspaces = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "current_password",
            "new_password",
            "first_name",
            "last_name",
            "phone_number",
            "role",
            "is_platform_admin",
            "workspaces",
            "is_active",
            "date_joined",
        )
        read_only_fields = (
            "id",
            "role",
            "is_platform_admin",
            "workspaces",
            "is_active",
            "date_joined",
        )

    def get_is_platform_admin(self, obj) -> bool:
        return is_platform_admin(obj)

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.instance)
        return value

    def validate(self, attrs):
        email = attrs.get("email", self.instance.email)
        changing_email = email.casefold() != self.instance.email.casefold()
        changing_password = bool(attrs.get("new_password"))
        if changing_email or changing_password:
            current_password = attrs.get("current_password")
            if not current_password or not self.instance.check_password(current_password):
                raise serializers.ValidationError({"current_password": "Enter your current password to change sign-in details."})
        return attrs

    def update(self, instance, validated_data):
        validated_data.pop("current_password", None)
        new_password = validated_data.pop("new_password", None)
        instance = super().update(instance, validated_data)
        if new_password:
            instance.set_password(new_password)
            instance.save(update_fields=["password"])
        return instance

    def get_workspaces(self, obj) -> list[dict]:
        return serialize_user_workspaces(obj)


class AdminUserSerializer(serializers.ModelSerializer):
    """Serializer for platform administrators to view and manage user accounts."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "phone_number",
            "role",
            "is_active",
            "is_staff",
            "date_joined",
            "last_login",
        )
        read_only_fields = ("id", "email", "date_joined", "last_login")
