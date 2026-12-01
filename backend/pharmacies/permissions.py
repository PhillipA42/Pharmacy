from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import PharmacyStaff
from .tenant import resolve_workspace_membership


class IsWorkspaceMember(BasePermission):
    """Allow access only to active members of an ACTIVE pharmacy workspace."""

    allowed_roles: set[str] | None = None

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        membership = resolve_workspace_membership(request)
        if self.allowed_roles is not None:
            return membership.role in self.allowed_roles
        return True


class IsWorkspaceOwner(IsWorkspaceMember):
    allowed_roles = {PharmacyStaff.Role.OWNER}


class IsWorkspacePharmacistOrOwner(IsWorkspaceMember):
    allowed_roles = {PharmacyStaff.Role.OWNER, PharmacyStaff.Role.PHARMACIST}


class IsWorkspacePrescriptionAccess(IsWorkspacePharmacistOrOwner):
    """Restrict prescription records to pharmacy owners and pharmacists."""


class IsWorkspaceDeliveryAccess(IsWorkspaceMember):
    """Allow owners, pharmacists, and workspace-assigned delivery drivers."""

    allowed_roles = {
        PharmacyStaff.Role.OWNER,
        PharmacyStaff.Role.PHARMACIST,
        PharmacyStaff.Role.DELIVERY_DRIVER,
    }


class IsWorkspaceInventoryAccess(IsWorkspaceMember):
    allowed_roles = {
        PharmacyStaff.Role.OWNER,
        PharmacyStaff.Role.PHARMACIST,
        PharmacyStaff.Role.INVENTORY_MANAGER,
    }


class IsWorkspaceSalesAccess(IsWorkspaceMember):
    allowed_roles = {
        PharmacyStaff.Role.OWNER,
        PharmacyStaff.Role.PHARMACIST,
        PharmacyStaff.Role.CASHIER,
        PharmacyStaff.Role.ASSISTANT,
    }


class IsWorkspaceCashierOrAbove(IsWorkspaceMember):
    allowed_roles = {
        PharmacyStaff.Role.OWNER,
        PharmacyStaff.Role.PHARMACIST,
        PharmacyStaff.Role.CASHIER,
    }


class IsWorkspaceCatalogAccess(IsWorkspaceMember):
    """Allow all workspace members to read catalog; restrict writes to inventory/pharmacist/owner."""

    write_roles = {
        PharmacyStaff.Role.OWNER,
        PharmacyStaff.Role.PHARMACIST,
        PharmacyStaff.Role.INVENTORY_MANAGER,
    }

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.pharmacy_membership.role in self.write_roles
