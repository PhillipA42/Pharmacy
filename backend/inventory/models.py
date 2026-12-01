import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def generate_po_number() -> str:
    """Generate a unique purchase order number."""
    date_part = timezone.localdate().strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:6].upper()
    return f"PO-{date_part}-{random_part}"


class StockBatch(models.Model):
    """Inventory batch for a medication, scoped to a pharmacy workspace."""

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="stock_batches",
    )
    medication = models.ForeignKey(
        "catalog.Medication",
        on_delete=models.PROTECT,
        related_name="stock_batches",
    )
    batch_number = models.CharField(max_length=80)
    quantity = models.PositiveIntegerField(default=0)
    reorder_level = models.PositiveIntegerField(default=10)
    unit_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    expiry_date = models.DateField()
    is_active = models.BooleanField(default=True)
    received_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "stock batches"
        ordering = ["expiry_date", "received_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["medication", "batch_number"],
                name="unique_medication_batch",
            )
        ]
        indexes = [
            models.Index(fields=["pharmacy", "is_active"]),
            models.Index(fields=["pharmacy", "expiry_date"]),
            models.Index(fields=["expiry_date"]),
            models.Index(fields=["medication", "is_active"]),
        ]

    @property
    def is_expired(self) -> bool:
        return self.expiry_date < timezone.localdate()

    @property
    def is_low_stock(self) -> bool:
        return self.quantity <= self.reorder_level

    def __str__(self):
        return f"{self.medication.name} - Batch {self.batch_number} ({self.quantity})"


class StockMovement(models.Model):
    """Audit log of all stock changes on a batch within a pharmacy."""

    class MovementType(models.TextChoices):
        RESTOCK = "RESTOCK", "Restock"
        PURCHASE = "PURCHASE", "Purchase Order Receipt"
        SALE = "SALE", "Sale / Dispense"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        EXPIRED = "EXPIRED", "Expired / Write-off"
        RETURN = "RETURN", "Customer Return"

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="stock_movements",
    )
    batch = models.ForeignKey(
        StockBatch,
        on_delete=models.PROTECT,
        related_name="movements",
    )
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity_change = models.IntegerField()
    reason = models.CharField(max_length=255, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["pharmacy", "movement_type", "created_at"]),
            models.Index(fields=["movement_type", "created_at"]),
        ]

    def __str__(self):
        return f"{self.movement_type} ({self.quantity_change:+d}) on {self.batch}"


class Supplier(models.Model):
    """Medicine supplier scoped to a pharmacy workspace."""

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="suppliers",
    )
    name = models.CharField(max_length=180)
    contact_person = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy", "name"],
                name="unique_supplier_name_per_pharmacy",
            )
        ]
        indexes = [
            models.Index(fields=["pharmacy", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.pharmacy.name})"


class PurchaseOrder(models.Model):
    """Supplier purchase order for restocking pharmacy inventory."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ORDERED = "ORDERED", "Ordered"
        RECEIVED = "RECEIVED", "Received"
        CANCELLED = "CANCELLED", "Cancelled"

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="purchase_orders",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    po_number = models.CharField(max_length=40, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ORDERED,
    )
    ordered_at = models.DateTimeField(null=True, blank=True)
    expected_date = models.DateField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    total_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_purchase_orders",
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_purchase_orders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy", "po_number"],
                name="unique_po_number_per_pharmacy",
            )
        ]
        indexes = [
            models.Index(fields=["pharmacy", "status"]),
        ]

    def save(self, *args, **kwargs):
        if not self.po_number:
            candidate = generate_po_number()
            while PurchaseOrder.objects.filter(
                pharmacy_id=self.pharmacy_id, po_number=candidate
            ).exists():
                candidate = generate_po_number()
            self.po_number = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.po_number} - {self.supplier.name} ({self.status})"


class PurchaseOrderItem(models.Model):
    """Line item in a supplier purchase order."""

    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    medication = models.ForeignKey(
        "catalog.Medication",
        on_delete=models.PROTECT,
        related_name="purchase_order_items",
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    line_total = models.DecimalField(max_digits=12, decimal_places=2)
    batch_number = models.CharField(max_length=80, blank=True)
    expiry_date = models.DateField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["purchase_order", "medication"],
                name="unique_po_medication",
            )
        ]

    def __str__(self):
        return f"{self.medication.name} x{self.quantity}"
