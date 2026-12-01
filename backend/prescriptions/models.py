from django.conf import settings
from .storage import PrivatePrescriptionStorage
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models


class Prescription(models.Model):
    """Prescription record owned by one pharmacy workspace and customer."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="prescriptions",
    )
    patient = models.ForeignKey(
        "orders.Customer",
        on_delete=models.PROTECT,
        related_name="prescriptions",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_prescriptions",
    )
    document = models.FileField(
        upload_to="prescriptions/",
        storage=PrivatePrescriptionStorage(),
        validators=[
            FileExtensionValidator(
                allowed_extensions=["jpg", "jpeg", "png", "webp", "pdf"]
            )
        ],
    )
    doctor_name = models.CharField(max_length=150, blank=True)
    clinic_name = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_prescriptions",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    valid_until = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["pharmacy", "status", "created_at"]),
            models.Index(fields=["patient", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"Prescription #{self.pk} - {self.patient.email} ({self.status})"


class PrescriptionItem(models.Model):
    """Medication and approved quantity linked to a prescription."""

    prescription = models.ForeignKey(
        Prescription,
        on_delete=models.CASCADE,
        related_name="items",
    )
    medication = models.ForeignKey(
        "catalog.Medication",
        on_delete=models.PROTECT,
        related_name="prescription_items",
    )
    prescribed_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    dosage_instructions = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["prescription", "medication"],
                name="unique_prescription_medication",
            )
        ]

    def __str__(self):
        return f"{self.medication.name} x{self.prescribed_quantity}"
