from django.conf import settings as django_settings
from django.core.validators import RegexValidator
from django.db import models

from config.utils import generate_unique_slug


class Pharmacy(models.Model):
    """Independent pharmacy workspace (tenant) provisioned by the platform owner."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        DEACTIVATED = "DEACTIVATED", "Deactivated"

    class StorefrontTheme(models.TextChoices):
        PROFESSIONAL = "professional", "Professional Pharmacy"
        LUXURY = "luxury", "Luxury Wellness"
        CARE = "care", "Care & Delivery"
        WELLNESS = "wellness", "Wellness Market"
        CLINICAL = "clinical", "Clean Clinical"
        CLINICAL_CARE = "clinical_care", "Clinical Care"
        DIGITAL_PHARMACY = "digital_pharmacy", "Digital Pharmacy"
        SIMPLE = "simple", "Simple Starter"

    name = models.CharField(max_length=180, unique=True)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    custom_domain = models.CharField(
        max_length=253,
        unique=True,
        blank=True,
        null=True,
        validators=[
            RegexValidator(
                r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?))*$",
                "Enter a valid domain name without a scheme or path.",
            )
        ],
    )
    owner = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_pharmacies",
        null=True,
        blank=True,
    )
    license_number = models.CharField(max_length=100, unique=True)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=20)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    county = models.CharField(max_length=100, blank=True)
    logo = models.ImageField(upload_to="pharmacies/logos/", blank=True, null=True)
    storefront_enabled = models.BooleanField(default=False)
    storefront_delivery_enabled = models.BooleanField(default=True)
    storefront_pickup_enabled = models.BooleanField(default=True)
    storefront_tagline = models.CharField(max_length=180, blank=True)
    storefront_description = models.TextField(blank=True)
    storefront_primary_color = models.CharField(
        max_length=7,
        default="#087F5B",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$")],
    )
    storefront_accent_color = models.CharField(
        max_length=7,
        default="#D1FAE5",
        validators=[RegexValidator(r"^#[0-9A-Fa-f]{6}$")],
    )
    storefront_banner = models.ImageField(
        upload_to="pharmacies/storefronts/", blank=True, null=True
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    status_reason = models.TextField(blank=True)
    settings = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="provisioned_pharmacies",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "pharmacies"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["city"]),
        ]

    @property
    def is_operational(self) -> bool:
        return self.status == self.Status.ACTIVE

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = generate_unique_slug(self, self.name)
        self.custom_domain = (self.custom_domain or "").strip().lower().rstrip(".") or None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.status})"


class PharmacyStaff(models.Model):
    """Workspace membership and role assignment for a user inside a pharmacy."""

    class Role(models.TextChoices):
        OWNER = "OWNER", "Pharmacy Owner"
        PHARMACIST = "PHARMACIST", "Pharmacist"
        CASHIER = "CASHIER", "Cashier"
        INVENTORY_MANAGER = "INVENTORY_MANAGER", "Inventory Manager"
        ASSISTANT = "ASSISTANT", "Pharmacy Assistant"
        DELIVERY_DRIVER = "DELIVERY_DRIVER", "Delivery Driver"

    pharmacy = models.ForeignKey(
        Pharmacy,
        on_delete=models.CASCADE,
        related_name="staff_members",
    )
    user = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="pharmacy_memberships",
    )
    role = models.CharField(
        max_length=24,
        choices=Role.choices,
        default=Role.ASSISTANT,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "pharmacy staff"
        constraints = [
            models.UniqueConstraint(
                fields=["pharmacy", "user"],
                name="unique_pharmacy_staff_member",
            )
        ]
        indexes = [
            models.Index(fields=["user", "is_active"]),
            models.Index(fields=["pharmacy", "role", "is_active"]),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.pharmacy.name} ({self.role})"
