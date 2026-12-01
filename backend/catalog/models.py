from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from config.utils import generate_unique_slug


class Category(models.Model):
    """Therapeutic or product category scoped to a pharmacy workspace."""

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="categories",
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy", "name"],
                name="unique_category_name_per_pharmacy",
            ),
            models.UniqueConstraint(
                fields=["pharmacy", "slug"],
                name="unique_category_slug_per_pharmacy",
            ),
        ]
        indexes = [
            models.Index(fields=["pharmacy", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(
                self,
                self.name,
                scope_filters={"pharmacy_id": self.pharmacy_id},
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.pharmacy.name})"


class Medication(models.Model):
    """Medication or pharmacy product scoped to a pharmacy workspace."""

    class DosageForm(models.TextChoices):
        TABLET = "TABLET", "Tablet"
        CAPSULE = "CAPSULE", "Capsule"
        SYRUP = "SYRUP", "Syrup"
        INJECTION = "INJECTION", "Injection"
        CREAM = "CREAM", "Cream / Ointment"
        DROPS = "DROPS", "Drops"
        INHALER = "INHALER", "Inhaler"
        OTHER = "OTHER", "Other"

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="medications",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="medications",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, blank=True)
    brand_name = models.CharField(max_length=200, blank=True)
    generic_name = models.CharField(max_length=200, blank=True)
    sku = models.CharField(max_length=64)
    dosage_form = models.CharField(
        max_length=20,
        choices=DosageForm.choices,
        default=DosageForm.TABLET,
    )
    strength = models.CharField(max_length=80, blank=True)
    pack_size = models.CharField(max_length=80, blank=True)
    manufacturer = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    requires_prescription = models.BooleanField(default=False)
    image = models.ImageField(upload_to="medications/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy", "sku"],
                name="unique_medication_sku_per_pharmacy",
            ),
            models.UniqueConstraint(
                fields=["pharmacy", "slug"],
                name="unique_medication_slug_per_pharmacy",
            ),
        ]
        indexes = [
            models.Index(fields=["pharmacy", "is_active"]),
            models.Index(fields=["pharmacy", "requires_prescription", "is_active"]),
            models.Index(fields=["name"]),
            models.Index(fields=["generic_name"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            slug_source = f"{self.name}-{self.strength}" if self.strength else self.name
            self.slug = generate_unique_slug(
                self,
                slug_source,
                scope_filters={"pharmacy_id": self.pharmacy_id},
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.strength})" if self.strength else self.name
