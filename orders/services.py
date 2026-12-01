from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from catalog.models import Medication
from inventory.models import StockMovement
from inventory.services import adjust_batch_stock, deduct_stock_fefo
from notifications.models import Notification
from notifications.services import notify_user
from prescriptions.models import Prescription

from .models import Order, OrderItem

ALLOWED_STATUS_TRANSITIONS = {
    Order.Status.PENDING: {Order.Status.CONFIRMED, Order.Status.CANCELLED},
    Order.Status.CONFIRMED: {
        Order.Status.PREPARING,
        Order.Status.OUT_FOR_DELIVERY,
        Order.Status.CANCELLED,
    },
    Order.Status.PREPARING: {Order.Status.OUT_FOR_DELIVERY, Order.Status.CANCELLED},
    Order.Status.OUT_FOR_DELIVERY: {Order.Status.DELIVERED},
    Order.Status.DELIVERED: set(),
    Order.Status.CANCELLED: set(),
}

CANCELLABLE_STATUSES = {
    Order.Status.PENDING,
    Order.Status.CONFIRMED,
    Order.Status.PREPARING,
}


def _validate_prescription_for_items(customer, prescription: Prescription | None, requested_items):
    """Ensure any prescription-only medications are backed by a valid approved prescription."""
    rx_items = [(med, qty) for med, qty in requested_items if med.requires_prescription]
    if not rx_items:
        return

    if prescription is None:
        names = ", ".join(med.name for med, _ in rx_items)
        raise ValidationError(
            f"An approved prescription is required for: {names}."
        )

    if prescription.patient_id != customer.id:
        raise ValidationError("You can only use your own approved prescription.")

    if prescription.status != Prescription.Status.APPROVED:
        raise ValidationError(
            f"Prescription #{prescription.pk} is {prescription.status}; it must be APPROVED."
        )

    if prescription.valid_until and prescription.valid_until < timezone.localdate():
        raise ValidationError(f"Prescription #{prescription.pk} has expired.")

    approved_items = {
        item.medication_id: item.prescribed_quantity
        for item in prescription.items.all()
    }
    if approved_items:
        for med, qty in rx_items:
            if med.id not in approved_items:
                raise ValidationError(
                    f"{med.name} is not included in prescription #{prescription.pk}."
                )
            if qty > approved_items[med.id]:
                raise ValidationError(
                    f"Requested quantity ({qty}) for {med.name} exceeds prescribed quantity "
                    f"({approved_items[med.id]})."
                )


@transaction.atomic
def create_order(
    *,
    customer,
    items_data: list[dict],
    delivery_address: str,
    delivery_phone: str = "",
    notes: str = "",
    prescription: Prescription | None = None,
) -> Order:
    """Create an order, validate prescriptions, and atomically deduct stock via FEFO."""
    if not items_data:
        raise ValidationError("An order must contain at least one item.")

    medication_ids = [item["medication"].id for item in items_data]
    if len(medication_ids) != len(set(medication_ids)):
        raise ValidationError("Duplicate medications are not allowed in an order.")

    medications = {
        med.id: med
        for med in Medication.objects.select_related("category").filter(
            id__in=medication_ids,
            is_active=True,
            category__is_active=True,
        )
    }
    if len(medications) != len(medication_ids):
        raise ValidationError("One or more requested medications are unavailable.")

    requested_items = [
        (medications[item["medication"].id], item["quantity"])
        for item in items_data
    ]

    _validate_prescription_for_items(customer, prescription, requested_items)

    order = Order.objects.create(
        customer=customer,
        prescription=prescription,
        delivery_address=delivery_address,
        delivery_phone=delivery_phone or getattr(customer, "phone_number", ""),
        notes=notes,
        status=Order.Status.PENDING,
    )

    total_amount = Decimal("0.00")
    order_items = []
    for med, qty in requested_items:
        deduct_stock_fefo(
            medication_id=med.id,
            quantity=qty,
            performed_by=customer,
            reason=f"Order {order.order_number}",
        )
        line_total = med.unit_price * qty
        total_amount += line_total
        order_items.append(
            OrderItem(
                order=order,
                medication=med,
                quantity=qty,
                unit_price=med.unit_price,
                line_total=line_total,
            )
        )

    OrderItem.objects.bulk_create(order_items)
    order.total_amount = total_amount
    order.stock_deducted = True
    order.save(update_fields=["total_amount", "stock_deducted", "updated_at"])

    notify_user(
        recipient=customer,
        notification_type=Notification.Type.ORDER,
        title="Order placed",
        message=f"Your order {order.order_number} totaling {order.total_amount} has been placed.",
        metadata={"order_id": order.id, "order_number": order.order_number},
    )
    return order


@transaction.atomic
def cancel_order(order_id: int, actor) -> Order:
    """Cancel an order and restore any FEFO-deducted stock."""
    order = Order.objects.select_for_update().get(pk=order_id)

    if order.status not in CANCELLABLE_STATUSES:
        raise ValidationError(
            f"Orders in status {order.status} cannot be cancelled."
        )

    if order.stock_deducted:
        sale_movements = StockMovement.objects.filter(
            movement_type=StockMovement.MovementType.SALE,
            reason=f"Order {order.order_number}",
        )
        for movement in sale_movements:
            adjust_batch_stock(
                batch_id=movement.batch_id,
                movement_type=StockMovement.MovementType.RETURN,
                quantity_change=-movement.quantity_change,
                performed_by=actor,
                reason=f"Cancelled Order {order.order_number}",
            )
        order.stock_deducted = False

    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "stock_deducted", "updated_at"])

    notify_user(
        recipient=order.customer,
        notification_type=Notification.Type.ORDER,
        title="Order cancelled",
        message=f"Order {order.order_number} has been cancelled.",
        metadata={"order_id": order.id, "order_number": order.order_number},
    )
    return order


@transaction.atomic
def transition_order_status(order_id: int, new_status: str, actor) -> Order:
    """Transition an order to a valid next status."""
    order = Order.objects.select_for_update().get(pk=order_id)

    if new_status == Order.Status.CANCELLED:
        return cancel_order(order.id, actor)

    allowed = ALLOWED_STATUS_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise ValidationError(
            f"Cannot transition order from {order.status} to {new_status}."
        )

    order.status = new_status
    order.save(update_fields=["status", "updated_at"])

    notify_user(
        recipient=order.customer,
        notification_type=Notification.Type.ORDER,
        title=f"Order {new_status.replace('_', ' ').title()}",
        message=f"Your order {order.order_number} is now {new_status}.",
        metadata={"order_id": order.id, "order_number": order.order_number, "status": new_status},
    )
    return order
