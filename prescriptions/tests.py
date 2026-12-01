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
from pharmacies.models import Pharmacy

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
        self.patient = User.objects.create_user(
            email="patient@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.other_patient = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.pharmacist = User.objects.create_user(
            email="pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.PHARMACIST,
        )

    def _sample_file(self):
        return SimpleUploadedFile(
            "rx.pdf",
            b"%PDF-1.4 sample prescription bytes",
            content_type="application/pdf",
        )

    def test_patient_upload_and_isolation(self):
        self.client.force_authenticate(user=self.patient)
        resp = self.client.post(
            reverse("prescriptions:prescription-list"),
            {
                "document": self._sample_file(),
                "doctor_name": "Dr. Kamau",
                "clinic_name": "Nairobi Clinic",
            },
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["status"], Prescription.Status.PENDING)
        rx_id = resp.data["id"]

        self.client.force_authenticate(user=self.other_patient)
        other_list = self.client.get(reverse("prescriptions:prescription-list"))
        self.assertEqual(other_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(other_list.data["results"]), 0)

        other_detail = self.client.get(
            reverse("prescriptions:prescription-detail", args=[rx_id])
        )
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_cannot_review_and_pharmacist_can_approve_with_items(self):
        rx = Prescription.objects.create(
            patient=self.patient,
            document=self._sample_file(),
            doctor_name="Dr. Wanjiku",
        )

        self.client.force_authenticate(user=self.patient)
        forbidden = self.client.post(
            reverse("prescriptions:prescription-review", args=[rx.id]),
            {"status": Prescription.Status.APPROVED},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.pharmacist)
        review_resp = self.client.post(
            reverse("prescriptions:prescription-review", args=[rx.id]),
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
        self.assertEqual(review_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(review_resp.data["status"], Prescription.Status.APPROVED)
        self.assertEqual(len(review_resp.data["items"]), 1)

        # Patient can no longer edit once approved
        self.client.force_authenticate(user=self.patient)
        edit_resp = self.client.patch(
            reverse("prescriptions:prescription-detail", args=[rx.id]),
            {"notes": "Trying to edit"},
            format="json",
        )
        self.assertEqual(edit_resp.status_code, status.HTTP_400_BAD_REQUEST)
