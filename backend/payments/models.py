import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from .fields import EncryptedTextField


def generate_transaction_reference() -> str:
    """Generate a unique internal payment reference."""
    date_part = timezone.localdate().strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:8].upper()
    return f"PAY-{date_part}-{random_part}"


class Payment(models.Model):
    """Payment record associated with a pharmacy order/sale."""

    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        MPESA = "MPESA", "M-Pesa"
        CARD = "CARD", "Card"
        CASH_ON_DELIVERY = "CASH_ON_DELIVERY", "Cash on Delivery"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    pharmacy = models.ForeignKey(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="payments",
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    customer = models.ForeignKey(
        "orders.Customer",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="recorded_payments",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    method = models.CharField(
        max_length=24,
        choices=Method.choices,
        default=Method.CASH,
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    transaction_reference = models.CharField(max_length=100, unique=True, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    provider_payload = models.JSONField(default=dict, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["pharmacy", "status", "created_at"]),
            models.Index(fields=["order", "status"]),
            models.Index(fields=["customer", "status"]),
        ]

    def save(self, *args, **kwargs):
        if not self.transaction_reference:
            candidate = generate_transaction_reference()
            while Payment.objects.filter(transaction_reference=candidate).exists():
                candidate = generate_transaction_reference()
            self.transaction_reference = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.transaction_reference} - {self.order.order_number} ({self.status})"


class MpesaAccount(models.Model):
    class Environment(models.TextChoices):
        SANDBOX = "SANDBOX", "Sandbox"
        PRODUCTION = "PRODUCTION", "Production"

    class TransactionType(models.TextChoices):
        PAYBILL = "CustomerPayBillOnline", "PayBill"
        BUY_GOODS = "CustomerBuyGoodsOnline", "Till / Buy Goods"

    pharmacy = models.OneToOneField(
        "pharmacies.Pharmacy",
        on_delete=models.CASCADE,
        related_name="mpesa_account",
    )
    environment = models.CharField(
        max_length=12,
        choices=Environment.choices,
        default=Environment.SANDBOX,
    )
    shortcode = models.CharField(max_length=12)
    transaction_type = models.CharField(
        max_length=32,
        choices=TransactionType.choices,
        default=TransactionType.PAYBILL,
    )
    consumer_key = EncryptedTextField()
    consumer_secret = EncryptedTextField()
    passkey = EncryptedTextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_configured(self):
        return all(
            (self.shortcode, self.consumer_key, self.consumer_secret, self.passkey)
        )

    def __str__(self):
        return f"M-Pesa account for {self.pharmacy.name}"
