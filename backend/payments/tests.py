from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from inventory.models import StockBatch
from orders.models import Customer, Order
from orders.services import create_order
from pharmacies.models import Pharmacy, PharmacyStaff

from .models import MpesaAccount, Payment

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
        self.customer = Customer.objects.create(
            pharmacy=self.pharmacy,
            full_name="Test Customer",
            phone_number="+254712345678",
        )
        self.cashier = User.objects.create_user(
            email="cashier@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=self.cashier,
            role=PharmacyStaff.Role.CASHIER,
        )
        self.other_pharmacy = Pharmacy.objects.create(
            name="Other Pharmacy",
            license_number="PPB-PAY-2",
            phone_number="+254700000002",
            address="Other Rd",
            city="Nairobi",
        )
        self.other_cashier = User.objects.create_user(
            email="other-cashier@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.other_pharmacy,
            user=self.other_cashier,
            role=PharmacyStaff.Role.CASHIER,
        )
        self.order = create_order(
            pharmacy=self.pharmacy,
            served_by=self.cashier,
            customer=self.customer,
            items_data=[{"medication": self.med, "quantity": 2}],
        )
        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.pharmacy.id))

    def test_cashier_initiates_and_confirms_counter_payment(self):
        self.client.force_authenticate(user=self.cashier)
        init_resp = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.CASH},
            format="json",
        )
        self.assertEqual(init_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(init_resp.data["amount"]), Decimal("600.00"))
        self.assertEqual(init_resp.data["status"], Payment.Status.PENDING)
        payment_id = init_resp.data["id"]

        confirm_resp = self.client.post(
            reverse("payments:payment-confirm", args=[payment_id]),
            {},
            format="json",
        )
        self.assertEqual(confirm_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(confirm_resp.data["status"], Payment.Status.COMPLETED)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.COMPLETED)

    def test_other_workspace_cannot_record_payment_for_order(self):
        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.other_pharmacy.id))
        self.client.force_authenticate(user=self.other_cashier)
        response = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.CARD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_failed_payment_can_be_retried(self):
        self.client.force_authenticate(user=self.cashier)
        first = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.CASH},
            format="json",
        )
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)

        fail_resp = self.client.post(
            reverse("payments:payment-fail", args=[first.data["id"]]),
            {"provider_payload": {"reason": "Voided"}},
            format="json",
        )
        self.assertEqual(fail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(fail_resp.data["status"], Payment.Status.FAILED)

        retry = self.client.post(
            reverse("payments:payment-list"),
            {"order": self.order.id, "method": Payment.Method.CARD},
            format="json",
        )
        self.assertEqual(retry.status_code, status.HTTP_201_CREATED)

    @override_settings(
        MPESA_CALLBACK_URL="https://api.example.test/api/payments/mpesa/callback/"
    )
    def test_owner_mpesa_credentials_are_encrypted_and_never_returned(self):
        owner = User.objects.create_user(
            email="owner@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=owner,
            role=PharmacyStaff.Role.OWNER,
        )
        self.client.force_authenticate(user=owner)
        response = self.client.put(
            reverse("payments:mpesa-account"),
            {
                "environment": MpesaAccount.Environment.SANDBOX,
                "shortcode": "174379",
                "transaction_type": MpesaAccount.TransactionType.PAYBILL,
                "consumer_key": "owner-consumer-key",
                "consumer_secret": "owner-consumer-secret",
                "passkey": "owner-passkey",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertTrue(response.data["configured"])
        self.assertTrue(response.data["checkout_enabled"])
        self.assertNotIn("consumer_key", response.data)
        self.assertNotIn("consumer_secret", response.data)
        self.assertNotIn("passkey", response.data)

        account = MpesaAccount.objects.get(pharmacy=self.pharmacy)
        self.assertEqual(account.consumer_key, "owner-consumer-key")
        self.assertEqual(account.consumer_secret, "owner-consumer-secret")
        self.assertEqual(account.passkey, "owner-passkey")
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT consumer_key FROM "
                f"{connection.ops.quote_name(MpesaAccount._meta.db_table)} "
                "WHERE id = %s",
                [account.id],
            )
            stored_value = cursor.fetchone()[0]
        self.assertNotEqual(stored_value, account.consumer_key)
        self.assertNotIn(account.consumer_key, stored_value)
