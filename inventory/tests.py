from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from pharmacies.models import Pharmacy

from .models import StockBatch, StockMovement
from .services import deduct_stock_fefo, get_available_stock

User = get_user_model()


class InventoryTests(APITestCase):
    def setUp(self):
        self.pharmacy = Pharmacy.objects.create(
            name="Test Pharmacy",
            license_number="PPB-INV-1",
            phone_number="+254700000001",
            address="Test Rd",
            city="Nairobi",
        )
        self.category = Category.objects.create(pharmacy=self.pharmacy, name="Pain Relief")
        self.med = Medication.objects.create(
            pharmacy=self.pharmacy,
            category=self.category,
            name="Ibuprofen",
            sku="IBU-400",
            unit_price=Decimal("120.00"),
        )
        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.pharmacist = User.objects.create_user(
            email="pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.PHARMACIST,
        )
        self.today = timezone.localdate()

    def test_customer_cannot_access_batches_but_can_view_availability(self):
        StockBatch.objects.create(
            medication=self.med,
            batch_number="B-ACTIVE",
            quantity=25,
            expiry_date=self.today + timedelta(days=90),
        )
        StockBatch.objects.create(
            medication=self.med,
            batch_number="B-EXPIRED",
            quantity=100,
            expiry_date=self.today - timedelta(days=1),
        )

        self.client.force_authenticate(user=self.customer)
        batches_resp = self.client.get(reverse("inventory:batch-list"))
        self.assertEqual(batches_resp.status_code, status.HTTP_403_FORBIDDEN)

        avail_resp = self.client.get(
            reverse("inventory:medication-availability", args=[self.med.id])
        )
        self.assertEqual(avail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(avail_resp.data["available_quantity"], 25)
        self.assertTrue(avail_resp.data["in_stock"])

    def test_pharmacist_create_and_adjust_batch_logs_movements(self):
        self.client.force_authenticate(user=self.pharmacist)
        create_resp = self.client.post(
            reverse("inventory:batch-list"),
            {
                "medication": self.med.id,
                "batch_number": "BATCH-01",
                "quantity": 30,
                "reorder_level": 10,
                "unit_cost": "65.00",
                "expiry_date": (self.today + timedelta(days=60)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        batch_id = create_resp.data["id"]

        adjust_resp = self.client.post(
            reverse("inventory:batch-adjust", args=[batch_id]),
            {
                "movement_type": StockMovement.MovementType.ADJUSTMENT,
                "quantity_change": -5,
                "reason": "Damaged blister pack",
            },
            format="json",
        )
        self.assertEqual(adjust_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(adjust_resp.data["quantity"], 25)
        self.assertEqual(StockMovement.objects.filter(batch_id=batch_id).count(), 2)

    def test_fefo_deduction_uses_soonest_expiring_non_expired_batch_first(self):
        StockBatch.objects.create(
            medication=self.med,
            batch_number="B-EXPIRED",
            quantity=50,
            expiry_date=self.today - timedelta(days=2),
        )
        soon_batch = StockBatch.objects.create(
            medication=self.med,
            batch_number="B-SOON",
            quantity=10,
            expiry_date=self.today + timedelta(days=15),
        )
        later_batch = StockBatch.objects.create(
            medication=self.med,
            batch_number="B-LATER",
            quantity=20,
            expiry_date=self.today + timedelta(days=120),
        )

        self.assertEqual(get_available_stock(self.med.id), 30)
        deduct_stock_fefo(self.med.id, 15, performed_by=self.pharmacist, reason="Order #1")

        soon_batch.refresh_from_db()
        later_batch.refresh_from_db()
        self.assertEqual(soon_batch.quantity, 0)
        self.assertEqual(later_batch.quantity, 15)

        with self.assertRaises(ValidationError):
            deduct_stock_fefo(self.med.id, 20)
