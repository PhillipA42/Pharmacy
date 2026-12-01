from django.core.exceptions import ValidationError
from rest_framework.exceptions import PermissionDenied

from .models import Pharmacy, PharmacyStaff


def resolve_workspace_membership(request) -> PharmacyStaff:
    """Resolve and validate the active pharmacy workspace membership for the request."""
    cached = getattr(request, "_cached_pharmacy_membership", None)
    if cached is not None:
        return cached

    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        raise PermissionDenied("Authentication is required.")

    raw_pharmacy_id = request.headers.get("X-Pharmacy-ID")
    memberships = PharmacyStaff.objects.select_related("pharmacy").filter(
        user=user,
        is_active=True,
    )

    if raw_pharmacy_id is not None:
        raw_str = str(raw_pharmacy_id).strip()
        if not raw_str.isdigit():
            raise PermissionDenied("Invalid X-Pharmacy-ID header.")
        membership = memberships.filter(pharmacy_id=int(raw_str)).first()
        if membership is None:
            raise PermissionDenied("You do not have access to this pharmacy workspace.")
    else:
        matched = list(memberships[:2])
        if not matched:
            raise PermissionDenied("No pharmacy workspace is assigned to your account.")
        if len(matched) > 1:
            raise PermissionDenied(
                "Multiple workspaces assigned; specify the X-Pharmacy-ID header."
            )
        membership = matched[0]

    if membership.pharmacy.status != Pharmacy.Status.ACTIVE:
        raise PermissionDenied(
            f"Pharmacy workspace '{membership.pharmacy.name}' is {membership.pharmacy.status}."
        )

    request._cached_pharmacy_membership = membership
    request.pharmacy = membership.pharmacy
    request.pharmacy_membership = membership
    return membership


def validate_same_pharmacy(obj, pharmacy: Pharmacy, field_name: str) -> None:
    """Verify that a related object belongs to the given pharmacy workspace."""
    if obj is not None and getattr(obj, "pharmacy_id", None) != pharmacy.id:
        raise ValidationError(
            {field_name: f"Selected {field_name} does not belong to your pharmacy workspace."}
        )
