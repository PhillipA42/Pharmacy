from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from notifications.models import Notification
from notifications.services import notify_user
from orders.models import Order
from pharmacies.models import PharmacyStaff

from .models import Payment


@transaction.atomic
def initiate_payment(
    *,
    pharmacy,
    order_id: int,
    actor,
    method: str,
    phone_number: str = "",
) -> Payment:
    """Create a pending payment for a pharmacy order using server-computed total."""
    if not PharmacyStaff.objects.filter(
        pharmacy=pharmacy,
        user=actor,
        is_active=True,
        role__in={
            PharmacyStaff.Role.OWNER,
            PharmacyStaff.Role.PHARMACIST,
            PharmacyStaff.Role.CASHIER,
        },
    ).exists():
        raise ValidationError("User is not authorized to record payments in this pharmacy.")

    order = (
        Order.objects.select_for_update()
        .select_related("customer")
        .get(pk=order_id, pharmacy=pharmacy)
    )

    if order.status == Order.Status.CANCELLED:
        raise ValidationError("Cannot initiate payment for a cancelled order.")

    if order.total_amount <= 0:
        raise ValidationError("Order total must be greater than zero.")

    if order.payments.filter(status=Payment.Status.COMPLETED).exists():
        raise ValidationError("This order has already been paid.")

    if order.payments.filter(status=Payment.Status.PENDING).exists():
        raise ValidationError("There is already a pending payment for this order.")

    resolved_phone = (
        phone_number.strip()
        or order.delivery_phone
        or (order.customer.phone_number if order.customer else "")
    )
    if method == Payment.Method.MPESA and not resolved_phone:
        raise ValidationError("A phone_number is required for M-Pesa payments.")

    return Payment.objects.create(
        pharmacy=pharmacy,
        order=order,
        customer=order.customer,
        recorded_by=actor,
        amount=order.total_amount,
        method=method,
        phone_number=resolved_phone,
        status=Payment.Status.PENDING,
    )


@transaction.atomic
def confirm_payment(
    payment_id: int,
    *,
    pharmacy,
    transaction_reference: str = "",
    provider_payload: dict | None = None,
) -> Payment:
    """Mark a pending payment as completed and confirm/complete a pending order."""
    payment = (
        Payment.objects.select_for_update()
        .select_related("order")
        .get(pk=payment_id, pharmacy=pharmacy)
    )
    order = Order.objects.select_for_update().get(pk=payment.order_id, pharmacy=pharmacy)

    if payment.status != Payment.Status.PENDING:
        raise ValidationError(
            f"Only PENDING payments can be confirmed (current: {payment.status})."
        )

    if order.status == Order.Status.CANCELLED:
        raise ValidationError("Cannot confirm payment for a cancelled order.")

    if (
        order.payments.filter(status=Payment.Status.COMPLETED)
        .exclude(pk=payment.pk)
        .exists()
    ):
        raise ValidationError("This order already has a completed payment.")

    if transaction_reference:
        if (
            Payment.objects.filter(transaction_reference=transaction_reference)
            .exclude(pk=payment.pk)
            .exists()
        ):
            raise ValidationError("A payment with this transaction_reference already exists.")
        payment.transaction_reference = transaction_reference

    if provider_payload is not None:
        payment.provider_payload = provider_payload

    payment.status = Payment.Status.COMPLETED
    payment.paid_at = timezone.now()
    payment.save(
        update_fields=[
            "transaction_reference",
            "provider_payload",
            "status",
            "paid_at",
            "updated_at",
        ]
    )

    if order.status == Order.Status.PENDING:
        order.status = (
            Order.Status.COMPLETED
            if order.sale_type == Order.SaleType.COUNTER and order.served_by_id
            else Order.Status.CONFIRMED
        )
        order.save(update_fields=["status", "updated_at"])

    if order.customer and order.customer.account_id:
        notify_user(
            recipient=order.customer.account,
            notification_type=Notification.Type.PAYMENT,
            title="Payment received",
            message=f"Payment for order {order.order_number} was received.",
            metadata={"payment_id": payment.id, "order_id": order.id},
        )

    return payment


@transaction.atomic
def fail_payment(
    payment_id: int,
    *,
    pharmacy,
    provider_payload: dict | None = None,
) -> Payment:
    """Mark a pending payment as failed."""
    payment = Payment.objects.select_for_update().get(pk=payment_id, pharmacy=pharmacy)
    if payment.status != Payment.Status.PENDING:
        raise ValidationError(
            f"Only PENDING payments can be marked failed (current: {payment.status})."
        )

    if provider_payload is not None:
        payment.provider_payload = provider_payload
    payment.status = Payment.Status.FAILED
    payment.save(update_fields=["provider_payload", "status", "updated_at"])
    if payment.customer and payment.customer.account_id:
        notify_user(
            recipient=payment.customer.account,
            notification_type=Notification.Type.PAYMENT,
            title="Payment unsuccessful",
            message=f"Payment for order {payment.order.order_number} was unsuccessful.",
            metadata={"payment_id": payment.id, "order_id": payment.order_id},
        )
    return payment


@transaction.atomic
def refund_payment(
    payment_id: int,
    *,
    pharmacy,
    provider_payload: dict | None = None,
) -> Payment:
    """Mark a completed payment as refunded."""
    payment = (
        Payment.objects.select_for_update()
        .select_related("order", "pharmacy__owner")
        .get(pk=payment_id, pharmacy=pharmacy)
    )
    if payment.status != Payment.Status.COMPLETED:
        raise ValidationError(
            f"Only COMPLETED payments can be refunded (current: {payment.status})."
        )

    if provider_payload is not None:
        payment.provider_payload = provider_payload
    payment.status = Payment.Status.REFUNDED
    payment.save(update_fields=["provider_payload", "status", "updated_at"])

    if pharmacy.owner:
        notify_user(
            recipient=pharmacy.owner,
            notification_type=Notification.Type.PAYMENT,
            title="Payment refunded",
            message=f"Payment {payment.transaction_reference} for order {payment.order.order_number} was refunded.",
            metadata={"payment_id": payment.id, "order_id": payment.order_id},
        )
    return payment
