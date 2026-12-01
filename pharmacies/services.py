from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from accounts.permissions import is_platform_admin
from notifications.models import Notification
from notifications.services import notify_user

from .models import Pharmacy, PharmacyStaff

User = get_user_model()


def _ensure_owner_membership(pharmacy: Pharmacy, owner) -> None:
    if is_platform_admin(owner):
        raise ValidationError("A platform administrator cannot be assigned as a pharmacy owner.")
    membership, created = PharmacyStaff.objects.get_or_create(
        pharmacy=pharmacy,
        user=owner,
        defaults={"role": PharmacyStaff.Role.OWNER, "is_active": True},
    )
    if not created:
        membership.role = PharmacyStaff.Role.OWNER
        membership.is_active = True
        membership.save(update_fields=["role", "is_active", "updated_at"])


@transaction.atomic
def provision_pharmacy(
    *,
    created_by,
    owner_user=None,
    owner_data: dict | None = None,
    **pharmacy_data,
) -> Pharmacy:
    """Create a pharmacy workspace and provision its pharmacy owner."""
    if owner_user is None and owner_data is not None:
        password = owner_data.pop("password")
        owner_user = User.objects.create_user(
            password=password,
            role=User.Role.WORKSPACE_USER,
            **owner_data,
        )

    if owner_user is not None and is_platform_admin(owner_user):
        raise ValidationError("A platform administrator cannot be assigned as a pharmacy owner.")

    pharmacy = Pharmacy.objects.create(
        owner=owner_user,
        created_by=created_by,
        **pharmacy_data,
    )

    if owner_user is not None:
        _ensure_owner_membership(pharmacy, owner_user)
        notify_user(
            recipient=owner_user,
            notification_type=Notification.Type.SYSTEM,
            title="Pharmacy workspace provisioned",
            message=f"Your pharmacy workspace '{pharmacy.name}' has been created and is ready.",
            metadata={"pharmacy_id": pharmacy.id, "status": pharmacy.status},
        )

    return pharmacy


@transaction.atomic
def assign_pharmacy_owner(pharmacy_id: int, *, new_owner_id: int) -> Pharmacy:
    """Assign or transfer ownership of a pharmacy workspace."""
    pharmacy = Pharmacy.objects.select_for_update().get(pk=pharmacy_id)
    new_owner = User.objects.get(pk=new_owner_id)
    if is_platform_admin(new_owner):
        raise ValidationError("A platform administrator cannot be assigned as a pharmacy owner.")

    previous_owner_id = pharmacy.owner_id
    if previous_owner_id and previous_owner_id != new_owner.id:
        PharmacyStaff.objects.filter(
            pharmacy=pharmacy,
            user_id=previous_owner_id,
            role=PharmacyStaff.Role.OWNER,
        ).update(role=PharmacyStaff.Role.PHARMACIST)

    pharmacy.owner = new_owner
    pharmacy.save(update_fields=["owner", "updated_at"])
    _ensure_owner_membership(pharmacy, new_owner)

    notify_user(
        recipient=new_owner,
        notification_type=Notification.Type.SYSTEM,
        title="Pharmacy ownership assigned",
        message=f"You have been assigned as owner of pharmacy workspace '{pharmacy.name}'.",
        metadata={"pharmacy_id": pharmacy.id},
    )
    return pharmacy


@transaction.atomic
def set_pharmacy_status(
    pharmacy_id: int,
    *,
    new_status: str,
    reason: str = "",
) -> Pharmacy:
    """Activate, suspend, or deactivate a pharmacy workspace."""
    pharmacy = Pharmacy.objects.select_for_update().select_related("owner").get(pk=pharmacy_id)

    if new_status not in {
        Pharmacy.Status.ACTIVE,
        Pharmacy.Status.SUSPENDED,
        Pharmacy.Status.DEACTIVATED,
    }:
        raise ValidationError("Invalid pharmacy workspace status.")

    if new_status in {Pharmacy.Status.SUSPENDED, Pharmacy.Status.DEACTIVATED} and not reason.strip():
        raise ValidationError(f"A reason is required when setting status to {new_status}.")

    pharmacy.status = new_status
    pharmacy.status_reason = reason.strip() if new_status != Pharmacy.Status.ACTIVE else ""
    pharmacy.save(update_fields=["status", "status_reason", "updated_at"])

    if pharmacy.owner:
        notify_user(
            recipient=pharmacy.owner,
            notification_type=Notification.Type.SYSTEM,
            title=f"Workspace {new_status.title()}",
            message=(
                f"Your pharmacy workspace '{pharmacy.name}' is now {new_status}."
                + (f" Reason: {pharmacy.status_reason}" if pharmacy.status_reason else "")
            ),
            metadata={"pharmacy_id": pharmacy.id, "status": new_status},
        )
    return pharmacy
