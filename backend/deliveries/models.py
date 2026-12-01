import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def generate_tracking_code() -> str:
    """Generate a unique delivery tracking code."""
    date_part = timezone.localdate().strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:6].upper()
    return f"DEL-{date_part}-{random_part}"


class Delivery(models.Model):
    """Delivery tracking record scoped to the pharmacy that owns its order."""

    class Status(models.TextChoices):
        PENDING_ASSIGNMENT = "PENDING_ASSIGNMENT", "Pending Assignment"
        ASSIGNED = "ASSIGNED", "Assigned"
        PICKED_UP = "PICKED_UP", "Picked Up"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELIVERED = "DELIVERED", "Delivered"
        FAILED = "FAILED", "Delivery Failed"

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="deliveries",
    )
    order = models.OneToOneField(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="delivery",
    )
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="assigned_deliveries",
    )
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PENDING_ASSIGNMENT,
    )
    tracking_code = models.CharField(max_length=32, unique=True, blank=True)
    delivery_address = models.CharField(max_length=255)
    recipient_phone = models.CharField(max_length=20, blank=True)
    delivery_notes = models.TextField(blank=True)
    assigned_at = models.DateTimeField(null=True, blank=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "deliveries"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["pharmacy", "status", "created_at"]),
            models.Index(fields=["driver", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.tracking_code:
            candidate = generate_tracking_code()
            while Delivery.objects.filter(tracking_code=candidate).exists():
                candidate = generate_tracking_code()
            self.tracking_code = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.tracking_code} - {self.order.order_number} ({self.status})"
