from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from notifications.models import Notification
from notifications.services import notify_user
from orders.models import Order
from pharmacies.models import PharmacyStaff

from .models import Delivery

User = get_user_model()

ALLOWED_DELIVERY_TRANSITIONS = {
    Delivery.Status.PENDING_ASSIGNMENT: {
        Delivery.Status.ASSIGNED,
        Delivery.Status.FAILED,
    },
    Delivery.Status.ASSIGNED: {
        Delivery.Status.PICKED_UP,
        Delivery.Status.IN_TRANSIT,
        Delivery.Status.FAILED,
    },
    Delivery.Status.PICKED_UP: {
        Delivery.Status.IN_TRANSIT,
        Delivery.Status.DELIVERED,
        Delivery.Status.FAILED,
    },
    Delivery.Status.IN_TRANSIT: {
        Delivery.Status.DELIVERED,
        Delivery.Status.FAILED,
    },
    Delivery.Status.FAILED: {Delivery.Status.ASSIGNED},
    Delivery.Status.DELIVERED: set(),
}

DISPATCHABLE_ORDER_STATUSES = {
    Order.Status.CONFIRMED,
    Order.Status.PREPARING,
    Order.Status.OUT_FOR_DELIVERY,
}


def _validate_driver(driver, pharmacy) -> None:
    if not driver.is_active:
        raise ValidationError("Selected delivery driver is inactive.")
    if not PharmacyStaff.objects.filter(
        pharmacy=pharmacy,
        user=driver,
        role=PharmacyStaff.Role.DELIVERY_DRIVER,
        is_active=True,
    ).exists():
        raise ValidationError("Assigned user must be an active delivery driver in this pharmacy.")


@transaction.atomic
def create_delivery(
    *,
    pharmacy,
    order_id: int,
    driver_id: int | None = None,
    delivery_address: str = "",
    recipient_phone: str = "",
    delivery_notes: str = "",
) -> Delivery:
    """Create a delivery record for a confirmed/preparing order."""
    order = (
        Order.objects.select_for_update()
        .select_related("customer")
        .get(pk=order_id, pharmacy=pharmacy)
    )

    if order.sale_type != Order.SaleType.DELIVERY:
        raise ValidationError("A delivery can only be created for a delivery order.")

    if hasattr(order, "delivery"):
        raise ValidationError(f"Delivery already exists for order {order.order_number}.")

    if order.status not in DISPATCHABLE_ORDER_STATUSES:
        raise ValidationError(
            f"Cannot create delivery for order in status {order.status}."
        )

    driver = None
    status = Delivery.Status.PENDING_ASSIGNMENT
    assigned_at = None

    if driver_id is not None:
        driver = User.objects.get(pk=driver_id)
        _validate_driver(driver, pharmacy)
        status = Delivery.Status.ASSIGNED
        assigned_at = timezone.now()

    delivery = Delivery.objects.create(
        pharmacy=pharmacy,
        order=order,
        driver=driver,
        status=status,
        delivery_address=delivery_address.strip() or order.delivery_address,
        recipient_phone=recipient_phone.strip() or order.delivery_phone,
        delivery_notes=delivery_notes,
        assigned_at=assigned_at,
    )

    if driver is not None:
        notify_user(
            recipient=driver,
            notification_type=Notification.Type.DELIVERY,
            title="New delivery assigned",
            message=f"You have been assigned delivery {delivery.tracking_code} for order {order.order_number}.",
            metadata={"delivery_id": delivery.id, "order_id": order.id},
        )
        if order.customer and order.customer.account_id:
            notify_user(
                recipient=order.customer.account,
                notification_type=Notification.Type.DELIVERY,
                title="Courier assigned",
                message=f"A courier has been assigned to your order {order.order_number} ({delivery.tracking_code}).",
                metadata={"delivery_id": delivery.id, "order_id": order.id},
            )

    return delivery


@transaction.atomic
def assign_delivery_driver(delivery_id: int, *, pharmacy, driver_id: int) -> Delivery:
    """Assign or reassign a delivery driver."""
    delivery = (
        Delivery.objects.select_for_update()
        .select_related("order", "order__customer")
        .get(pk=delivery_id, pharmacy=pharmacy)
    )
    if delivery.status == Delivery.Status.DELIVERED:
        raise ValidationError("Cannot assign a driver to an already delivered order.")

    driver = User.objects.get(pk=driver_id)
    _validate_driver(driver, pharmacy)

    delivery.driver = driver
    delivery.assigned_at = timezone.now()
    if delivery.status in {Delivery.Status.PENDING_ASSIGNMENT, Delivery.Status.FAILED}:
        delivery.status = Delivery.Status.ASSIGNED
    delivery.save(update_fields=["driver", "assigned_at", "status", "updated_at"])

    notify_user(
        recipient=driver,
        notification_type=Notification.Type.DELIVERY,
        title="Delivery assigned",
        message=f"You have been assigned delivery {delivery.tracking_code} for order {delivery.order.order_number}.",
        metadata={"delivery_id": delivery.id, "order_id": delivery.order_id},
    )
    if delivery.order.customer and delivery.order.customer.account_id:
        notify_user(
            recipient=delivery.order.customer.account,
            notification_type=Notification.Type.DELIVERY,
            title="Courier assigned",
            message=f"A courier has been assigned to your order {delivery.order.order_number}.",
            metadata={"delivery_id": delivery.id, "order_id": delivery.order_id},
        )

    return delivery


@transaction.atomic
def update_delivery_status(
    delivery_id: int,
    *,
    pharmacy,
    new_status: str,
    actor,
    delivery_notes: str = "",
) -> Delivery:
    """Advance delivery status and sync order status and customer notifications."""
    delivery = (
        Delivery.objects.select_for_update()
        .select_related("order", "order__customer")
        .get(pk=delivery_id, pharmacy=pharmacy)
    )
    order = Order.objects.select_for_update().get(pk=delivery.order_id, pharmacy=pharmacy)

    workspace_manager = PharmacyStaff.objects.filter(
        pharmacy=pharmacy,
        user=actor,
        is_active=True,
        role__in={PharmacyStaff.Role.OWNER, PharmacyStaff.Role.PHARMACIST},
    ).exists()
    assigned_driver = (
        delivery.driver_id == actor.id
        and PharmacyStaff.objects.filter(
            pharmacy=pharmacy,
            user=actor,
            role=PharmacyStaff.Role.DELIVERY_DRIVER,
            is_active=True,
        ).exists()
    )
    if not workspace_manager and not assigned_driver:
        raise ValidationError("You can only update deliveries assigned to you.")

    allowed = ALLOWED_DELIVERY_TRANSITIONS.get(delivery.status, set())
    if new_status not in allowed:
        raise ValidationError(
            f"Cannot transition delivery from {delivery.status} to {new_status}."
        )

    if new_status == Delivery.Status.ASSIGNED and delivery.driver_id is None:
        raise ValidationError("Cannot set status to ASSIGNED without a driver.")

    now = timezone.now()
    delivery.status = new_status
    if delivery_notes:
        delivery.delivery_notes = delivery_notes

    if new_status in {Delivery.Status.PICKED_UP, Delivery.Status.IN_TRANSIT}:
        if delivery.dispatched_at is None:
            delivery.dispatched_at = now
        if order.status in {Order.Status.CONFIRMED, Order.Status.PREPARING}:
            order.status = Order.Status.OUT_FOR_DELIVERY
            order.save(update_fields=["status", "updated_at"])

    if new_status == Delivery.Status.DELIVERED:
        if delivery.dispatched_at is None:
            delivery.dispatched_at = now
        delivery.delivered_at = now
        if order.status != Order.Status.DELIVERED:
            order.status = Order.Status.DELIVERED
            order.save(update_fields=["status", "updated_at"])

    delivery.save(
        update_fields=[
            "status",
            "delivery_notes",
            "dispatched_at",
            "delivered_at",
            "updated_at",
        ]
    )

    if order.customer and order.customer.account_id:
        notify_user(
            recipient=order.customer.account,
            notification_type=Notification.Type.DELIVERY,
            title=f"Delivery {new_status.replace('_', ' ').title()}",
            message=f"Delivery {delivery.tracking_code} for order {order.order_number} is now {new_status}.",
            metadata={"delivery_id": delivery.id, "order_id": order.id, "status": new_status},
        )

    return delivery
