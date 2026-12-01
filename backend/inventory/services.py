from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from catalog.models import Medication
from notifications.models import Notification
from notifications.services import notify_user
from pharmacies.tenant import validate_same_pharmacy

from .models import (
    PurchaseOrder,
    PurchaseOrderItem,
    StockBatch,
    StockMovement,
    Supplier,
)


def get_available_stock(medication_id: int, *, pharmacy_id: int) -> int:
    """Return total sellable (active, non-expired) units for a medication."""
    today = timezone.localdate()
    filters = {
        "medication_id": medication_id,
        "is_active": True,
        "expiry_date__gte": today,
        "quantity__gt": 0,
    }
    filters["pharmacy_id"] = pharmacy_id
    result = StockBatch.objects.filter(**filters).aggregate(total=Sum("quantity"))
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
        pharmacy=batch.pharmacy,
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
    *,
    pharmacy_id: int,
) -> StockBatch:
    """Atomically adjust stock for a single batch and log the movement."""
    filters = {"pk": batch_id, "pharmacy_id": pharmacy_id}
    batch = StockBatch.objects.select_for_update().get(**filters)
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
    *,
    pharmacy_id: int,
) -> list[StockMovement]:
    """Deduct stock using First-Expired, First-Out (FEFO) with row-level locks."""
    if quantity <= 0:
        raise ValidationError("Deduction quantity must be greater than zero.")

    today = timezone.localdate()
    filters = {
        "medication_id": medication_id,
        "is_active": True,
        "expiry_date__gte": today,
        "quantity__gt": 0,
    }
    filters["pharmacy_id"] = pharmacy_id

    batches = list(
        StockBatch.objects.select_for_update()
        .filter(**filters)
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


@transaction.atomic
def create_purchase_order(
    *,
    pharmacy,
    supplier: Supplier,
    items_data: list[dict],
    created_by,
    status: str = PurchaseOrder.Status.ORDERED,
    expected_date=None,
    notes: str = "",
) -> PurchaseOrder:
    """Create a tenant-scoped supplier purchase order."""
    if not items_data:
        raise ValidationError("Purchase order must contain at least one item.")

    if status not in {PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.ORDERED}:
        raise ValidationError("New purchase orders must start as DRAFT or ORDERED.")

    validate_same_pharmacy(supplier, pharmacy, "supplier")

    med_ids = [item["medication"].id for item in items_data]
    if len(med_ids) != len(set(med_ids)):
        raise ValidationError("Duplicate medications are not allowed in a purchase order.")

    medications = {
        med.id: med
        for med in Medication.objects.filter(id__in=med_ids, pharmacy=pharmacy)
    }
    if len(medications) != len(med_ids):
        raise ValidationError(
            "One or more medications do not belong to your pharmacy workspace."
        )

    po = PurchaseOrder.objects.create(
        pharmacy=pharmacy,
        supplier=supplier,
        status=status,
        ordered_at=timezone.now() if status == PurchaseOrder.Status.ORDERED else None,
        expected_date=expected_date,
        notes=notes,
        created_by=created_by,
    )

    total_cost = Decimal("0.00")
    po_items = []
    for item in items_data:
        med = medications[item["medication"].id]
        qty = item["quantity"]
        unit_cost = item["unit_cost"]
        line_total = unit_cost * qty
        total_cost += line_total
        po_items.append(
            PurchaseOrderItem(
                purchase_order=po,
                medication=med,
                quantity=qty,
                unit_cost=unit_cost,
                line_total=line_total,
                batch_number=item.get("batch_number", ""),
                expiry_date=item.get("expiry_date"),
            )
        )

    PurchaseOrderItem.objects.bulk_create(po_items)
    po.total_cost = total_cost
    po.save(update_fields=["total_cost", "updated_at"])
    return po


@transaction.atomic
def receive_purchase_order(
    po_id: int,
    *,
    pharmacy,
    received_by,
    item_batches: list[dict] | None = None,
) -> PurchaseOrder:
    """Receive a purchase order and atomically create/update StockBatch & StockMovement."""
    po = (
        PurchaseOrder.objects.select_for_update()
        .select_related("supplier", "pharmacy__owner")
        .get(pk=po_id, pharmacy=pharmacy)
    )
    if po.status not in {PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.ORDERED}:
        raise ValidationError(f"Purchase order in status {po.status} cannot be received.")

    today = timezone.localdate()
    po_items = list(po.items.select_related("medication"))
    po_medication_ids = {item.medication_id for item in po_items}
    overrides = {}
    if item_batches:
        for entry in item_batches:
            medication = entry["medication"]
            if medication.id not in po_medication_ids:
                raise ValidationError(
                    f"Medication {medication.id} is not part of purchase order {po.po_number}."
                )
            validate_same_pharmacy(medication, pharmacy, "medication")
            if medication.id in overrides:
                raise ValidationError("Duplicate medication overrides are not allowed.")
            overrides[medication.id] = entry

    for item in po_items:
        override = overrides.get(item.medication_id, {})
        batch_number = (override.get("batch_number") or item.batch_number).strip()
        expiry_date = override.get("expiry_date") or item.expiry_date

        if not batch_number:
            raise ValidationError(
                f"batch_number is required to receive {item.medication.name}."
            )
        if expiry_date is None:
            raise ValidationError(
                f"expiry_date is required to receive {item.medication.name}."
            )
        if expiry_date < today:
            raise ValidationError(
                f"Cannot receive expired stock for {item.medication.name} ({expiry_date})."
            )

        if item.batch_number != batch_number or item.expiry_date != expiry_date:
            item.batch_number = batch_number
            item.expiry_date = expiry_date
            item.save(update_fields=["batch_number", "expiry_date"])

        batch = (
            StockBatch.objects.select_for_update()
            .filter(
                pharmacy=pharmacy,
                medication=item.medication,
                batch_number=batch_number,
            )
            .first()
        )
        if batch is None:
            batch = StockBatch.objects.create(
                pharmacy=pharmacy,
                medication=item.medication,
                batch_number=batch_number,
                quantity=item.quantity,
                unit_cost=item.unit_cost,
                expiry_date=expiry_date,
                is_active=True,
            )
            StockMovement.objects.create(
                pharmacy=pharmacy,
                batch=batch,
                movement_type=StockMovement.MovementType.PURCHASE,
                quantity_change=item.quantity,
                reason=f"PO {po.po_number}",
                performed_by=received_by,
            )
        else:
            batch.unit_cost = item.unit_cost
            batch.expiry_date = expiry_date
            batch.is_active = True
            batch.save(update_fields=["unit_cost", "expiry_date", "is_active", "updated_at"])
            _apply_batch_delta(
                batch=batch,
                movement_type=StockMovement.MovementType.PURCHASE,
                quantity_change=item.quantity,
                performed_by=received_by,
                reason=f"PO {po.po_number}",
            )

    po.status = PurchaseOrder.Status.RECEIVED
    po.received_by = received_by
    po.received_at = timezone.now()
    po.save(update_fields=["status", "received_by", "received_at", "updated_at"])

    if pharmacy.owner:
        notify_user(
            recipient=pharmacy.owner,
            notification_type=Notification.Type.INVENTORY,
            title="Purchase order received",
            message=f"Purchase order {po.po_number} from {po.supplier.name} has been received into stock.",
            metadata={"purchase_order_id": po.id, "po_number": po.po_number},
        )
    return po


@transaction.atomic
def cancel_purchase_order(po_id: int, *, pharmacy) -> PurchaseOrder:
    """Cancel a DRAFT or ORDERED purchase order."""
    po = PurchaseOrder.objects.select_for_update().get(pk=po_id, pharmacy=pharmacy)
    if po.status not in {PurchaseOrder.Status.DRAFT, PurchaseOrder.Status.ORDERED}:
        raise ValidationError(f"Purchase order in status {po.status} cannot be cancelled.")
    po.status = PurchaseOrder.Status.CANCELLED
    po.save(update_fields=["status", "updated_at"])
    return po
