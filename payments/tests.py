from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from inventory.models import StockBatch
from orders.models import Order
from orders.services import create_order
from pharmacies.models import Pharmacy

from .models import Payment

User = get_user_model()


class PaymentApiTests(APITestCase):
    def setUp(self):
        self.pharmacy = Pharmacy.objects.create(
            name="Test Pharmacy",
            license_number="PPB-PAY-1",
            phone_number="+254700000001",
            address="Test Rd",
            city="Nairobi",
        )
        self.category = Category.objects.create(pharmacy=self.pharmacy, name="Vitamins")
        self.med = Medication.objects.create(
            pharmacy=self.pharmacy,
            category=self.category,
            name="Vitamin C",
            sku="VITC-1000",
            unit_price=Decimal("300.00"),
        )
        StockBatch.objects.create(
            pharmacy=self.pharmacy,
            medication=self.med,
            batch_number="VIT-B1",
            quantity=20,
            expiry_date=timezone.localdate() + timedelta(days=180),
        )
        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="StrongPassword123!",
            phone_number="+254712345678",
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.pharmacist = User.objects.create_user(
            email="pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.PHARMACIST,
        )
        self.order = create_order(
            customer=self.customer,
            items_data=[{"medication": self.med, "quantity": 2}],
            delivery_address="CBD, Nairobi",
        )

    def test_customer_initiate_and_pharmacist_confirm_updates_order(self):
        self.client.force_authenticate(user=self.customer)
        init_resp = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.MPESA},
            format="json",
        )
        self.assertEqual(init_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(init_resp.data["amount"]), Decimal("600.00"))
        self.assertEqual(init_resp.data["status"], Payment.Status.PENDING)
        payment_id = init_resp.data["id"]

        # Customer cannot confirm their own payment
        forbidden = self.client.post(
            reverse("payments:payment-confirm", args=[payment_id]),
            {},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Pharmacist confirms payment -> order moves from PENDING to CONFIRMED
        self.client.force_authenticate(user=self.pharmacist)
        confirm_resp = self.client.post(
            reverse("payments:payment-confirm", args=[payment_id]),
            {"transaction_reference": "MPESA-QWE123RTY"},
            format="json",
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_resp.data["status"], Payment.Status.COMPLETED)
        self.assertEqual(confirm_resp.data["transaction_reference"], "MPESA-QWE123RTY")

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CONFIRMED)

    def test_other_customer_cannot_initiate_payment_and_failed_payment_allows_retry(self):
        self.client.force_authenticate(user=self.other_customer)
        other_resp = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.CARD},
            format="json",
        )
        self.assertEqual(other_resp.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.customer)
        first = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.MPESA},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        self.client.force_authenticate(user=self.pharmacist)
        fail_resp = self.client.post(
            reverse("payments:payment-fail", args=[first.data["id"]]),
            {"provider_payload": {"reason": "Insufficient funds"}},
            format="json",
        )
        self.assertEqual(fail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(fail_resp.data["status"], Payment.Status.FAILED)

        self.client.force_authenticate(user=self.customer)
        retry = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.CARD},
            format="json",
        )
        self.assertEqual(retry.status_code, status.HTTP_201_CREATED)
