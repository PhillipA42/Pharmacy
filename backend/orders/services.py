from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from catalog.models import Medication
from inventory.models import StockMovement
from inventory.services import adjust_batch_stock, deduct_stock_fefo
from notifications.models import Notification
from notifications.services import notify_user
from pharmacies.tenant import validate_same_pharmacy
from pharmacies.models import Pharmacy, PharmacyStaff
from prescriptions.models import Prescription

from .models import Customer, Order, OrderItem

ALLOWED_STATUS_TRANSITIONS = {
    Order.Status.PENDING: {
        Order.Status.CONFIRMED,
        Order.Status.COMPLETED,
        Order.Status.CANCELLED,
    },
    Order.Status.CONFIRMED: {
        Order.Status.PREPARING,
        Order.Status.OUT_FOR_DELIVERY,
        Order.Status.COMPLETED,
        Order.Status.CANCELLED,
    },
    Order.Status.PREPARING: {
        Order.Status.OUT_FOR_DELIVERY,
        Order.Status.COMPLETED,
        Order.Status.CANCELLED,
    },
    Order.Status.OUT_FOR_DELIVERY: {Order.Status.DELIVERED},
    Order.Status.DELIVERED: set(),
    Order.Status.COMPLETED: set(),
    Order.Status.CANCELLED: set(),
}

CANCELLABLE_STATUSES = {
    Order.Status.PENDING,
    Order.Status.CONFIRMED,
    Order.Status.PREPARING,
}


def _validate_prescription_for_items(prescription: Prescription | None, requested_items):
    """Ensure any prescription-only medications are backed by a valid approved prescription."""
    rx_items = [(med, qty) for med, qty in requested_items if med.requires_prescription]
    if not rx_items:
        return

    if prescription is None:
        names = ", ".join(med.name for med, _ in rx_items)
        raise ValidationError(
            f"An approved prescription is required for: {names}."
        )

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


def _validate_workspace_sales_user(user, pharmacy, field_name):
    if not PharmacyStaff.objects.filter(
        pharmacy=pharmacy,
        user=user,
        is_active=True,
        role__in={
            PharmacyStaff.Role.OWNER,
            PharmacyStaff.Role.PHARMACIST,
            PharmacyStaff.Role.CASHIER,
            PharmacyStaff.Role.ASSISTANT,
        },
    ).exists():
        raise ValidationError({field_name: "User is not authorized for sales in this pharmacy."})


@transaction.atomic
def create_order(
    *,
    pharmacy,
    served_by,
    items_data: list[dict],
    customer: Customer | None = None,
    sale_type: str = Order.SaleType.COUNTER,
    delivery_address: str = "",
    delivery_phone: str = "",
    notes: str = "",
    prescription: Prescription | None = None,
) -> Order:
    """Create a tenant-scoped sale/order, validate prescriptions, and deduct stock via FEFO."""
    if not items_data:
        raise ValidationError("An order must contain at least one item.")

    if pharmacy.status != Pharmacy.Status.ACTIVE:
        raise ValidationError("Sales are unavailable while this pharmacy is not active.")
    if served_by is not None:
        _validate_workspace_sales_user(served_by, pharmacy, "served_by")

    if customer is not None:
        validate_same_pharmacy(customer, pharmacy, "customer")

    resolved_address = delivery_address.strip() or (customer.address if customer else "")
    resolved_phone = delivery_phone.strip() or (customer.phone_number if customer else "")
    if sale_type == Order.SaleType.DELIVERY and not resolved_address:
        raise ValidationError("delivery_address is required for delivery orders.")

    medication_ids = [item["medication"].id for item in items_data]
    if len(medication_ids) != len(set(medication_ids)):
        raise ValidationError("Duplicate medications are not allowed in an order.")

    medications = {
        med.id: med
        for med in Medication.objects.select_related("category").filter(
            id__in=medication_ids,
            pharmacy=pharmacy,
            is_active=True,
            category__is_active=True,
        )
    }
    if len(medications) != len(medication_ids):
        raise ValidationError(
            "One or more requested medications are unavailable in this pharmacy."
        )

    requested_items = [
        (medications[item["medication"].id], item["quantity"])
        for item in items_data
    ]

    _validate_prescription_for_items(prescription, requested_items)
    if prescription is not None:
        if prescription.pharmacy_id != pharmacy.id:
            raise ValidationError("Prescription does not belong to this pharmacy.")
        if prescription.items.exclude(medication__pharmacy=pharmacy).exists():
            raise ValidationError("Prescription contains medications outside this pharmacy.")

    order = Order.objects.create(
        pharmacy=pharmacy,
        customer=customer,
        served_by=served_by,
        prescription=prescription,
        sale_type=sale_type,
        delivery_address=resolved_address,
        delivery_phone=resolved_phone,
        notes=notes,
        status=Order.Status.PENDING,
    )

    total_amount = Decimal("0.00")
    order_items = []
    for med, qty in requested_items:
        deduct_stock_fefo(
            medication_id=med.id,
            quantity=qty,
            performed_by=served_by,
            reason=f"Order {order.order_number}",
            pharmacy_id=pharmacy.id,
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

    if pharmacy.owner:
        notify_user(
            recipient=pharmacy.owner,
            notification_type=Notification.Type.ORDER,
            title="New order recorded",
            message=f"Order {order.order_number} totaling {order.total_amount} was created.",
            metadata={"order_id": order.id, "order_number": order.order_number},
        )
    if customer and customer.account_id:
        notify_user(
            recipient=customer.account,
            notification_type=Notification.Type.ORDER,
            title="Order received",
            message=f"Your order {order.order_number} has been received by {pharmacy.name}.",
            metadata={"order_id": order.id, "order_number": order.order_number},
        )
    return order


@transaction.atomic
def cancel_order(order_id: int, *, pharmacy, actor, customer_cancel=False) -> Order:
    """Cancel a pharmacy order and restore any FEFO-deducted stock."""
    order = Order.objects.select_for_update().get(pk=order_id, pharmacy=pharmacy)

    if customer_cancel and order.status != Order.Status.PENDING:
        raise ValidationError(
            "Customer cancellation is only available before the pharmacy accepts the order."
        )

    if order.status not in CANCELLABLE_STATUSES:
        raise ValidationError(
            f"Orders in status {order.status} cannot be cancelled."
        )

    if order.stock_deducted:
        sale_movements = StockMovement.objects.filter(
            pharmacy=pharmacy,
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
                pharmacy_id=pharmacy.id,
            )
        order.stock_deducted = False

    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "stock_deducted", "updated_at"])
    from payments.models import Payment

    Payment.objects.filter(
        pharmacy=pharmacy,
        order=order,
        status=Payment.Status.PENDING,
    ).update(
        status=Payment.Status.FAILED,
        provider_payload={"failure_reason": "Order cancelled"},
        updated_at=timezone.now(),
    )
    if order.customer and order.customer.account_id:
        notify_user(
            recipient=order.customer.account,
            notification_type=Notification.Type.ORDER,
            title="Order cancelled",
            message=f"Your order {order.order_number} from {pharmacy.name} was cancelled.",
            metadata={"order_id": order.id, "status": Order.Status.CANCELLED},
        )
    return order


@transaction.atomic
def transition_order_status(order_id: int, *, pharmacy, new_status: str, actor) -> Order:
    """Transition a pharmacy order to a valid next status."""
    order = Order.objects.select_for_update().get(pk=order_id, pharmacy=pharmacy)

    if new_status == Order.Status.CANCELLED:
        return cancel_order(order.id, pharmacy=pharmacy, actor=actor)

    allowed = ALLOWED_STATUS_TRANSITIONS.get(order.status, set())
    if new_status not in allowed:
        raise ValidationError(
            f"Cannot transition order from {order.status} to {new_status}."
        )

    order.status = new_status
    order.save(update_fields=["status", "updated_at"])
    if order.customer and order.customer.account_id:
        notify_user(
            recipient=order.customer.account,
            notification_type=Notification.Type.ORDER,
            title=f"Order {new_status.replace('_', ' ').title()}",
            message=f"Your order {order.order_number} is now {new_status.lower().replace('_', ' ')}.",
            metadata={"order_id": order.id, "status": new_status},
        )
    return order
