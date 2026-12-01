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


NON_OWNER_STAFF_ROLES = {
    PharmacyStaff.Role.PHARMACIST,
    PharmacyStaff.Role.CASHIER,
    PharmacyStaff.Role.INVENTORY_MANAGER,
    PharmacyStaff.Role.ASSISTANT,
    PharmacyStaff.Role.DELIVERY_DRIVER,
}


@transaction.atomic
def add_workspace_staff(
    *,
    pharmacy: Pharmacy,
    email: str,
    role: str,
    password: str | None = None,
    first_name: str = "",
    last_name: str = "",
    phone_number: str = "",
) -> PharmacyStaff:
    """Add an existing user or provision a new user as staff in a pharmacy workspace."""
    if role not in NON_OWNER_STAFF_ROLES:
        raise ValidationError(
            "Staff role must be a supported non-owner pharmacy role."
        )

    user = User.objects.filter(email__iexact=email).first()
    if user is None:
        if not password:
            raise ValidationError(
                {"password": "Password is required when creating a new staff account."}
            )
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            phone_number=phone_number,
            role=User.Role.WORKSPACE_USER,
        )
    else:
        if is_platform_admin(user):
            raise ValidationError(
                "A platform administrator cannot be added as pharmacy staff."
            )

    existing = PharmacyStaff.objects.filter(pharmacy=pharmacy, user=user).first()
    if existing:
        if existing.role == PharmacyStaff.Role.OWNER:
            raise ValidationError("Cannot overwrite the pharmacy owner's role via staff management.")
        if existing.is_active:
            raise ValidationError("This user is already an active staff member in this pharmacy.")
        existing.role = role
        existing.is_active = True
        existing.save(update_fields=["role", "is_active", "updated_at"])
        membership = existing
    else:
        membership = PharmacyStaff.objects.create(
            pharmacy=pharmacy,
            user=user,
            role=role,
            is_active=True,
        )

    notify_user(
        recipient=user,
        notification_type=Notification.Type.SYSTEM,
        title="Added to pharmacy workspace",
        message=f"You have been added to '{pharmacy.name}' as {membership.get_role_display()}.",
        metadata={"pharmacy_id": pharmacy.id, "role": membership.role},
    )
    return membership


@transaction.atomic
def update_workspace_staff(
    membership_id: int,
    *,
    pharmacy: Pharmacy,
    role: str | None = None,
    is_active: bool | None = None,
) -> PharmacyStaff:
    """Update a workspace staff member's role or active status."""
    membership = (
        PharmacyStaff.objects.select_for_update()
        .select_related("user")
        .get(pk=membership_id, pharmacy=pharmacy)
    )
    if membership.role == PharmacyStaff.Role.OWNER:
        raise ValidationError("The pharmacy owner's membership cannot be modified or deactivated here.")

    update_fields = ["updated_at"]
    if role is not None:
        if role not in NON_OWNER_STAFF_ROLES:
            raise ValidationError(
                "Staff role must be a supported non-owner pharmacy role."
            )
        membership.role = role
        update_fields.append("role")

    if is_active is not None:
        membership.is_active = is_active
        update_fields.append("is_active")

    membership.save(update_fields=update_fields)
    return membership
