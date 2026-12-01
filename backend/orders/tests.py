import tempfile
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from inventory.models import StockBatch
from pharmacies.models import Pharmacy, PharmacyStaff
from prescriptions.models import Prescription, PrescriptionItem

from .models import Customer, Order

User = get_user_model()
TEMP_MEDIA_DIR = tempfile.TemporaryDirectory()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_DIR.name)
class OrderApiTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        TEMP_MEDIA_DIR.cleanup()

    def setUp(self):
        self.pharmacy = Pharmacy.objects.create(
            name="Test Pharmacy",
            license_number="PPB-ORD-1",
            phone_number="+254700000001",
            address="Test Rd",
            city="Nairobi",
        )
        self.category = Category.objects.create(pharmacy=self.pharmacy, name="General")
        self.otc_med = Medication.objects.create(
            pharmacy=self.pharmacy,
            category=self.category,
            name="Paracetamol",
            sku="PCM-500",
            unit_price=Decimal("50.00"),
            requires_prescription=False,
        )
        self.rx_med = Medication.objects.create(
            pharmacy=self.pharmacy,
            category=self.category,
            name="Amoxicillin",
            sku="AMX-500",
            unit_price=Decimal("250.00"),
            requires_prescription=True,
        )
        self.today = timezone.localdate()
        self.otc_batch = StockBatch.objects.create(
            pharmacy=self.pharmacy,
            medication=self.otc_med,
            batch_number="PCM-B1",
            quantity=20,
            expiry_date=self.today + timedelta(days=90),
        )
        self.rx_batch = StockBatch.objects.create(
            pharmacy=self.pharmacy,
            medication=self.rx_med,
            batch_number="AMX-B1",
            quantity=15,
            expiry_date=self.today + timedelta(days=90),
        )
        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="StrongPassword123!",
            phone_number="+254700000010",
            role=User.Role.CUSTOMER,
        )
        self.pharmacist = User.objects.create_user(
            email="pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.PHARMACIST,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=self.pharmacist,
            role=PharmacyStaff.Role.PHARMACIST,
        )
        self.pharmacy_customer = Customer.objects.create(
            pharmacy=self.pharmacy,
            full_name="Walk-in Customer",
            phone_number="+254700000010",
            address="Westlands, Nairobi",
        )
        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.pharmacy.id))

    def _create_approved_rx(self, qty=10):
        rx = Prescription.objects.create(
            pharmacy=self.pharmacy,
            patient=self.pharmacy_customer,
            submitted_by=self.pharmacist,
            document=SimpleUploadedFile("rx.pdf", b"%PDF-1.4 test", content_type="application/pdf"),
            status=Prescription.Status.APPROVED,
            reviewed_by=self.pharmacist,
            reviewed_at=timezone.now(),
            valid_until=self.today + timedelta(days=30),
        )
        PrescriptionItem.objects.create(
            prescription=rx,
            medication=self.rx_med,
            prescribed_quantity=qty,
        )
        return rx

    def test_otc_order_deducts_stock_and_cancel_restores_it(self):
        self.client.force_authenticate(user=self.pharmacist)
        create_resp = self.client.post(
            reverse("orders:order-list"),
            {
                "customer": self.pharmacy_customer.id,
                "sale_type": Order.SaleType.DELIVERY,
                "delivery_address": "Westlands, Nairobi",
                "items": [{"medication": self.otc_med.id, "quantity": 4}],
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(create_resp.data["total_amount"]), Decimal("200.00"))
        self.assertTrue(create_resp.data["stock_deducted"])

        self.otc_batch.refresh_from_db()
        self.assertEqual(self.otc_batch.quantity, 16)

        cancel_resp = self.client.post(
            reverse("orders:order-cancel", args=[create_resp.data["id"]])
        )
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_resp.data["status"], Order.Status.CANCELLED)
        self.assertFalse(cancel_resp.data["stock_deducted"])

        self.otc_batch.refresh_from_db()
        self.assertEqual(self.otc_batch.quantity, 20)

    def test_rx_medication_requires_approved_prescription_and_respects_quantity(self):
        self.client.force_authenticate(user=self.pharmacist)
        no_rx_resp = self.client.post(
            reverse("orders:order-list"),
            {
                "sale_type": Order.SaleType.DELIVERY,
                "delivery_address": "Kilimani, Nairobi",
                "items": [{"medication": self.rx_med.id, "quantity": 2}],
            },
            format="json",
        )
        self.assertEqual(no_rx_resp.status_code, status.HTTP_400_BAD_REQUEST)

        rx = self._create_approved_rx(qty=5)
        too_many_resp = self.client.post(
            reverse("orders:order-list"),
            {
                "prescription": rx.id,
                "sale_type": Order.SaleType.DELIVERY,
                "delivery_address": "Kilimani, Nairobi",
                "items": [{"medication": self.rx_med.id, "quantity": 6}],
            },
            format="json",
        )
        self.assertEqual(too_many_resp.status_code, status.HTTP_400_BAD_REQUEST)

        ok_resp = self.client.post(
            reverse("orders:order-list"),
            {
                "prescription": rx.id,
                "sale_type": Order.SaleType.DELIVERY,
                "delivery_address": "Kilimani, Nairobi",
                "items": [{"medication": self.rx_med.id, "quantity": 5}],
            },
            format="json",
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        self.rx_batch.refresh_from_db()
        self.assertEqual(self.rx_batch.quantity, 10)

    def test_rejects_customer_and_medication_from_another_workspace(self):
        other_pharmacy = Pharmacy.objects.create(
            name="Other Pharmacy",
            license_number="PPB-ORD-OTHER",
            phone_number="+254700000002",
            address="Other Rd",
            city="Nairobi",
        )
        other_customer = Customer.objects.create(
            pharmacy=other_pharmacy,
            full_name="Other Tenant Customer",
        )
        self.client.force_authenticate(user=self.pharmacist)
        response = self.client.post(
            reverse("orders:order-list"),
            {
                "customer": other_customer.id,
                "items": [{"medication": self.otc_med.id, "quantity": 1}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_counter_sale_does_not_require_delivery_details(self):
        self.client.force_authenticate(user=self.pharmacist)
        response = self.client.post(
            reverse("orders:order-list"),
            {"items": [{"medication": self.otc_med.id, "quantity": 1}]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["sale_type"], Order.SaleType.COUNTER)
