from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class StockBatch(models.Model):
    """Inventory batch for a medication, tracked by batch number and expiry date."""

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
    """Audit log of all stock changes on a batch."""

    class MovementType(models.TextChoices):
        RESTOCK = "RESTOCK", "Restock"
        SALE = "SALE", "Sale / Dispense"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        EXPIRED = "EXPIRED", "Expired / Write-off"
        RETURN = "RETURN", "Customer Return"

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
            models.Index(fields=["movement_type", "created_at"]),
        ]

    def __str__(self):
        return f"{self.movement_type} ({self.quantity_change:+d}) on {self.batch}"
