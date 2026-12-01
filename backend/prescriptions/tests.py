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
from orders.models import Customer
from pharmacies.models import Pharmacy, PharmacyStaff

from .models import Prescription

User = get_user_model()
TEMP_MEDIA_DIR = tempfile.TemporaryDirectory()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_DIR.name)
class PrescriptionApiTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        TEMP_MEDIA_DIR.cleanup()

    def setUp(self):
        self.pharmacy = Pharmacy.objects.create(
            name="Test Pharmacy",
            license_number="PPB-RX-1",
            phone_number="+254700000001",
            address="Test Rd",
            city="Nairobi",
        )
        self.category = Category.objects.create(pharmacy=self.pharmacy, name="Antibiotics")
        self.med = Medication.objects.create(
            pharmacy=self.pharmacy,
            category=self.category,
            name="Amoxicillin",
            sku="AMX-500",
            unit_price=Decimal("250.00"),
            requires_prescription=True,
        )
        self.customer = Customer.objects.create(
            pharmacy=self.pharmacy,
            full_name="Prescription Patient",
            email="patient@example.com",
        )
        self.pharmacist = User.objects.create_user(
            email="pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=self.pharmacist,
            role=PharmacyStaff.Role.PHARMACIST,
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
            license_number="PPB-RX-2",
            phone_number="+254700000002",
            address="Other Rd",
            city="Nairobi",
        )
        self.other_pharmacist = User.objects.create_user(
            email="other-pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.other_pharmacy,
            user=self.other_pharmacist,
            role=PharmacyStaff.Role.PHARMACIST,
        )
        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.pharmacy.id))

    def _sample_file(self):
        return SimpleUploadedFile(
            "rx.pdf",
            b"%PDF-1.4 sample prescription bytes",
            content_type="application/pdf",
        )

    def _create_prescription(self):
        return Prescription.objects.create(
            pharmacy=self.pharmacy,
            patient=self.customer,
            submitted_by=self.pharmacist,
            document=self._sample_file(),
            doctor_name="Dr. Wanjiku",
        )

    def test_workspace_staff_upload_and_prescription_isolation(self):
        self.client.force_authenticate(user=self.pharmacist)
        response = self.client.post(
            reverse("prescriptions:prescription-list"),
            {
                "patient": self.customer.id,
                "document": self._sample_file(),
                "doctor_name": "Dr. Kamau",
                "clinic_name": "Nairobi Clinic",
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Prescription.Status.PENDING)
        prescription_id = response.data["id"]

        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.other_pharmacy.id))
        self.client.force_authenticate(user=self.other_pharmacist)
        other_list = self.client.get(reverse("prescriptions:prescription-list"))
        self.assertEqual(other_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(other_list.data["results"]), 0)
        other_detail = self.client.get(
            reverse("prescriptions:prescription-detail", args=[prescription_id])
        )
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_only_pharmacist_or_owner_can_review_and_review_is_workspace_scoped(self):
        prescription = self._create_prescription()
        self.client.force_authenticate(user=self.cashier)
        forbidden = self.client.post(
            reverse("prescriptions:prescription-review", args=[prescription.id]),
            {"status": Prescription.Status.APPROVED},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.pharmacist)
        review_response = self.client.post(
            reverse("prescriptions:prescription-review", args=[prescription.id]),
            {
                "status": Prescription.Status.APPROVED,
                "review_notes": "Verified signature and dosage.",
                "valid_until": (timezone.localdate() + timedelta(days=30)).isoformat(),
                "items": [
                    {
                        "medication": self.med.id,
                        "prescribed_quantity": 21,
                        "dosage_instructions": "1 capsule every 8 hours for 7 days",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(review_response.status_code, status.HTTP_200_OK)
        self.assertEqual(review_response.data["status"], Prescription.Status.APPROVED)
        self.assertEqual(len(review_response.data["items"]), 1)

        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.other_pharmacy.id))
        self.client.force_authenticate(user=self.other_pharmacist)
        wrong_workspace = self.client.post(
            reverse("prescriptions:prescription-review", args=[prescription.id]),
            {"status": Prescription.Status.APPROVED},
            format="json",
        )
        self.assertEqual(wrong_workspace.status_code, status.HTTP_404_NOT_FOUND)

    def test_review_rejects_medication_from_another_pharmacy(self):
        prescription = self._create_prescription()
        other_category = Category.objects.create(
            pharmacy=self.other_pharmacy,
            name="Other medicines",
        )
        other_medication = Medication.objects.create(
            pharmacy=self.other_pharmacy,
            category=other_category,
            name="Other medicine",
            sku="OTHER-1",
            unit_price=Decimal("10.00"),
        )
        self.client.force_authenticate(user=self.pharmacist)
        response = self.client.post(
            reverse("prescriptions:prescription-review", args=[prescription.id]),
            {
                "status": Prescription.Status.APPROVED,
                "items": [
                    {"medication": other_medication.id, "prescribed_quantity": 1}
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_customer_from_another_workspace_cannot_be_attached(self):
        other_customer = Customer.objects.create(
            pharmacy=self.other_pharmacy,
            full_name="Other Pharmacy Customer",
        )
        self.client.force_authenticate(user=self.pharmacist)
        response = self.client.post(
            reverse("prescriptions:prescription-list"),
            {
                "patient": other_customer.id,
                "document": self._sample_file(),
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
