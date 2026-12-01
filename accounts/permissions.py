from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import User


def is_platform_admin(user) -> bool:
    """Return True if the user is authenticated and has platform-level admin privileges."""
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_superuser
            or user.role in {User.Role.PLATFORM_ADMIN, User.Role.ADMIN}
        )
    )


def is_admin(user) -> bool:
    """Alias for platform-level administrator checks."""
    return is_platform_admin(user)


def is_pharmacist_or_admin(user) -> bool:
    """Return True if the user is authenticated and has pharmacist or admin privileges."""
    return bool(
        user
        and user.is_authenticated
        and (is_platform_admin(user) or user.role == User.Role.PHARMACIST)
    )


class IsPlatformAdmin(BasePermission):
    """Allow access only to platform owners/administrators."""

    def has_permission(self, request, view):
        return is_platform_admin(request.user)


class IsAdminRole(IsPlatformAdmin):
    """Alias permission class for platform administrator access."""


class IsPharmacistOrAdmin(BasePermission):
    """Allow access only to pharmacists, admins, or superusers."""

    def has_permission(self, request, view):
        return is_pharmacist_or_admin(request.user)


class IsPharmacistOrAdminOrReadOnly(BasePermission):
    """Allow read-only access to anyone, and writes only to pharmacists or admins."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return is_pharmacist_or_admin(request.user)


class IsDeliveryPersonnel(BasePermission):
    """Allow access only to delivery personnel, admins, or superusers."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and user_has_delivery_role(request.user)
        )


def user_has_delivery_role(user) -> bool:
    """Return True if user is authenticated delivery personnel or platform admin."""
    return bool(
        user
        and user.is_authenticated
        and (is_platform_admin(user) or user.role == User.Role.DELIVERY)
    )


class IsDeliveryOrPharmacistOrAdmin(BasePermission):
    """Allow access to delivery personnel, pharmacists, admins, or superusers."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                is_pharmacist_or_admin(request.user)
                or request.user.role == User.Role.DELIVERY
            )
        )
