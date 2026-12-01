from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.text import slugify


def generate_unique_slug(instance, source_value: str) -> str:
    """Generate a unique slug for a model instance from source_value."""
    base_slug = slugify(source_value) or "item"
    model_class = instance.__class__
    slug = base_slug
    counter = 1

    while model_class.objects.filter(slug=slug).exclude(pk=instance.pk).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


class Category(models.Model):
    """Therapeutic or product category for pharmacy catalog items."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(self, self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Medication(models.Model):
    """Medication or pharmacy product available in the catalog."""

    class DosageForm(models.TextChoices):
        TABLET = "TABLET", "Tablet"
        CAPSULE = "CAPSULE", "Capsule"
        SYRUP = "SYRUP", "Syrup"
        INJECTION = "INJECTION", "Injection"
        CREAM = "CREAM", "Cream / Ointment"
        DROPS = "DROPS", "Drops"
        INHALER = "INHALER", "Inhaler"
        OTHER = "OTHER", "Other"

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="medications",
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    generic_name = models.CharField(max_length=200, blank=True)
    sku = models.CharField(max_length=64, unique=True)
    dosage_form = models.CharField(
        max_length=20,
        choices=DosageForm.choices,
        default=DosageForm.TABLET,
    )
    strength = models.CharField(max_length=80, blank=True)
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
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["generic_name"]),
            models.Index(fields=["requires_prescription", "is_active"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            slug_source = f"{self.name}-{self.strength}" if self.strength else self.name
            self.slug = generate_unique_slug(self, slug_source)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.strength})" if self.strength else self.name
