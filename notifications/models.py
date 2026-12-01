from django.conf import settings
from django.db import models


class Notification(models.Model):
    """In-app notification delivered to a user."""

    class Type(models.TextChoices):
        ORDER = "ORDER", "Order Update"
        PRESCRIPTION = "PRESCRIPTION", "Prescription Update"
        PAYMENT = "PAYMENT", "Payment Update"
        DELIVERY = "DELIVERY", "Delivery Update"
        INVENTORY = "INVENTORY", "Inventory Alert"
        SYSTEM = "SYSTEM", "System"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=20,
        choices=Type.choices,
        default=Type.SYSTEM,
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "created_at"]),
        ]

    def __str__(self):
        return f"[{self.notification_type}] {self.title} -> {self.recipient.email}"
