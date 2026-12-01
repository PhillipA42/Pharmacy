from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import User


def is_pharmacist_or_admin(user) -> bool:
    """Return True if the user is authenticated and has pharmacist or admin privileges."""
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.role in {User.Role.PHARMACIST, User.Role.ADMIN})
    )


class IsAdminRole(BasePermission):
    """Allow access only to admin users or superusers."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (request.user.is_superuser or request.user.role == User.Role.ADMIN)
        )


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
            and request.user.is_authenticated
            and (
                request.user.is_superuser
                or request.user.role in {User.Role.DELIVERY, User.Role.ADMIN}
            )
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
