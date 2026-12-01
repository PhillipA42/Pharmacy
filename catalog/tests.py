from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Category, Medication

User = get_user_model()


class CatalogApiTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Antibiotics")
        self.inactive_category = Category.objects.create(
            name="Archived", is_active=False
        )
        self.med = Medication.objects.create(
            category=self.category,
            name="Amoxicillin",
            generic_name="Amoxicillin Trihydrate",
            sku="AMX-500",
            dosage_form=Medication.DosageForm.CAPSULE,
            strength="500mg",
            unit_price=Decimal("250.00"),
            requires_prescription=True,
        )
        self.inactive_med = Medication.objects.create(
            category=self.category,
            name="Old Syrup",
            sku="OLD-100",
            unit_price=Decimal("100.00"),
            is_active=False,
        )
        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.pharmacist = User.objects.create_user(
            email="pharm@example.com",
            password="StrongPassword123!",
            role=User.Role.PHARMACIST,
        )

    def test_public_can_browse_only_active_medications(self):
        response = self.client.get(reverse("catalog:medication-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["sku"], "AMX-500")

    def test_customer_cannot_create_medication(self):
        self.client.force_authenticate(user=self.customer)
        response = self.client.post(
            reverse("catalog:medication-list"),
            {
                "category": self.category.id,
                "name": "Paracetamol",
                "sku": "PCM-500",
                "unit_price": "50.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_pharmacist_can_create_and_filter_medications(self):
        self.client.force_authenticate(user=self.pharmacist)
        create_resp = self.client.post(
            reverse("catalog:medication-list"),
            {
                "category": self.category.id,
                "name": "Paracetamol",
                "generic_name": "Acetaminophen",
                "sku": "PCM-500",
                "strength": "500mg",
                "unit_price": "50.00",
                "requires_prescription": False,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)

        filter_resp = self.client.get(
            reverse("catalog:medication-list"),
            {"requires_prescription": "false", "q": "acetaminophen"},
        )
        self.assertEqual(filter_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filter_resp.data["results"]), 1)
        self.assertEqual(filter_resp.data["results"][0]["sku"], "PCM-500")
