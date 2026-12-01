from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import StockBatch, StockMovement


def get_available_stock(medication_id: int) -> int:
    """Return total sellable (active, non-expired) units for a medication."""
    today = timezone.localdate()
    result = StockBatch.objects.filter(
        medication_id=medication_id,
        is_active=True,
        expiry_date__gte=today,
        quantity__gt=0,
    ).aggregate(total=Sum("quantity"))
    return result["total"] or 0


def _apply_batch_delta(
    batch: StockBatch,
    movement_type: str,
    quantity_change: int,
    performed_by=None,
    reason: str = "",
) -> StockMovement:
    """Update a locked StockBatch quantity and create its StockMovement entry."""
    if quantity_change == 0:
        raise ValidationError("Quantity change cannot be zero.")

    new_quantity = batch.quantity + quantity_change
    if new_quantity < 0:
        raise ValidationError(
            f"Insufficient stock in batch {batch.batch_number}: "
            f"available {batch.quantity}, requested change {quantity_change}."
        )

    batch.quantity = new_quantity
    batch.save(update_fields=["quantity", "updated_at"])

    return StockMovement.objects.create(
        batch=batch,
        movement_type=movement_type,
        quantity_change=quantity_change,
        reason=reason,
        performed_by=performed_by,
    )


@transaction.atomic
def adjust_batch_stock(
    batch_id: int,
    movement_type: str,
    quantity_change: int,
    performed_by=None,
    reason: str = "",
) -> StockBatch:
    """Atomically adjust stock for a single batch and log the movement."""
    batch = StockBatch.objects.select_for_update().get(pk=batch_id)
    _apply_batch_delta(
        batch=batch,
        movement_type=movement_type,
        quantity_change=quantity_change,
        performed_by=performed_by,
        reason=reason,
    )
    return batch


@transaction.atomic
def deduct_stock_fefo(
    medication_id: int,
    quantity: int,
    performed_by=None,
    reason: str = "",
) -> list[StockMovement]:
    """Deduct stock using First-Expired, First-Out (FEFO) with row-level locks."""
    if quantity <= 0:
        raise ValidationError("Deduction quantity must be greater than zero.")

    today = timezone.localdate()
    batches = list(
        StockBatch.objects.select_for_update()
        .filter(
            medication_id=medication_id,
            is_active=True,
            expiry_date__gte=today,
            quantity__gt=0,
        )
        .order_by("expiry_date", "received_at")
    )

    total_available = sum(b.quantity for b in batches)
    if total_available < quantity:
        raise ValidationError(
            f"Insufficient non-expired stock for medication {medication_id}: "
            f"available {total_available}, requested {quantity}."
        )

    remaining = quantity
    movements = []
    for batch in batches:
        if remaining == 0:
            break
        take = min(batch.quantity, remaining)
        movement = _apply_batch_delta(
            batch=batch,
            movement_type=StockMovement.MovementType.SALE,
            quantity_change=-take,
            performed_by=performed_by,
            reason=reason,
        )
        movements.append(movement)
        remaining -= take

    return movements
