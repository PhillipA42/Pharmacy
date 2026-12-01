from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.permissions import is_pharmacist_or_admin
from notifications.models import Notification
from notifications.services import notify_user
from orders.models import Order

from .models import Payment


@transaction.atomic
def initiate_payment(
    *,
    order_id: int,
    actor,
    method: str,
    phone_number: str = "",
) -> Payment:
    """Create a pending payment for an order using the order's server-computed total."""
    order = Order.objects.select_for_update().select_related("customer").get(pk=order_id)

    if not is_pharmacist_or_admin(actor) and order.customer_id != actor.id:
        raise ValidationError("You can only pay for your own orders.")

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
        or getattr(order.customer, "phone_number", "")
    )
    if method == Payment.Method.MPESA and not resolved_phone:
        raise ValidationError("A phone_number is required for M-Pesa payments.")

    return Payment.objects.create(
        order=order,
        customer=order.customer,
        amount=order.total_amount,
        method=method,
        phone_number=resolved_phone,
        status=Payment.Status.PENDING,
    )


@transaction.atomic
def confirm_payment(
    payment_id: int,
    *,
    transaction_reference: str = "",
    provider_payload: dict | None = None,
) -> Payment:
    """Mark a pending payment as completed and confirm a pending order."""
    payment = Payment.objects.select_for_update().select_related("order").get(pk=payment_id)
    order = Order.objects.select_for_update().get(pk=payment.order_id)

    if payment.status != Payment.Status.PENDING:
        raise ValidationError(f"Only PENDING payments can be confirmed (current: {payment.status}).")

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
        order.status = Order.Status.CONFIRMED
        order.save(update_fields=["status", "updated_at"])

    notify_user(
        recipient=payment.customer,
        notification_type=Notification.Type.PAYMENT,
        title="Payment confirmed",
        message=f"Payment {payment.transaction_reference} for order {order.order_number} is confirmed.",
        metadata={"payment_id": payment.id, "order_id": order.id},
    )

    return payment


@transaction.atomic
def fail_payment(payment_id: int, *, provider_payload: dict | None = None) -> Payment:
    """Mark a pending payment as failed."""
    payment = Payment.objects.select_for_update().select_related("order", "customer").get(pk=payment_id)
    if payment.status != Payment.Status.PENDING:
        raise ValidationError(f"Only PENDING payments can be marked failed (current: {payment.status}).")

    if provider_payload is not None:
        payment.provider_payload = provider_payload
    payment.status = Payment.Status.FAILED
    payment.save(update_fields=["provider_payload", "status", "updated_at"])

    notify_user(
        recipient=payment.customer,
        notification_type=Notification.Type.PAYMENT,
        title="Payment failed",
        message=f"Payment {payment.transaction_reference} for order {payment.order.order_number} failed.",
        metadata={"payment_id": payment.id, "order_id": payment.order_id},
    )
    return payment


@transaction.atomic
def refund_payment(payment_id: int, *, provider_payload: dict | None = None) -> Payment:
    """Mark a completed payment as refunded."""
    payment = Payment.objects.select_for_update().select_related("order", "customer").get(pk=payment_id)
    if payment.status != Payment.Status.COMPLETED:
        raise ValidationError(f"Only COMPLETED payments can be refunded (current: {payment.status}).")

    if provider_payload is not None:
        payment.provider_payload = provider_payload
    payment.status = Payment.Status.REFUNDED
    payment.save(update_fields=["provider_payload", "status", "updated_at"])

    notify_user(
        recipient=payment.customer,
        notification_type=Notification.Type.PAYMENT,
        title="Payment refunded",
        message=f"Payment {payment.transaction_reference} for order {payment.order.order_number} was refunded.",
        metadata={"payment_id": payment.id, "order_id": payment.order_id},
    )
    return payment
