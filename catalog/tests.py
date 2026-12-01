from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from pharmacies.models import Pharmacy, PharmacyStaff

from .models import Category, Medication

User = get_user_model()


class CatalogApiTests(APITestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            email="ownera@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        self.cashier_a = User.objects.create_user(
            email="cashiera@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        self.owner_b = User.objects.create_user(
            email="ownerb@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )

        self.pharmacy_a = Pharmacy.objects.create(
            name="Pharmacy A",
            owner=self.owner_a,
            license_number="PPB-A-100",
            phone_number="+254700000001",
            address="Street A",
            city="Nairobi",
        )
        self.pharmacy_b = Pharmacy.objects.create(
            name="Pharmacy B",
            owner=self.owner_b,
            license_number="PPB-B-200",
            phone_number="+254700000002",
            address="Street B",
            city="Mombasa",
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_a, user=self.owner_a, role=PharmacyStaff.Role.OWNER
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_a, user=self.cashier_a, role=PharmacyStaff.Role.CASHIER
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy_b, user=self.owner_b, role=PharmacyStaff.Role.OWNER
        )

        self.cat_a = Category.objects.create(pharmacy=self.pharmacy_a, name="Antibiotics")
        self.cat_b = Category.objects.create(pharmacy=self.pharmacy_b, name="Antibiotics")

        self.med_a = Medication.objects.create(
            pharmacy=self.pharmacy_a,
            category=self.cat_a,
            name="Amoxicillin",
            brand_name="Amoxil",
            generic_name="Amoxicillin Trihydrate",
            sku="AMX-500",
            dosage_form=Medication.DosageForm.CAPSULE,
            strength="500mg",
            pack_size="10x10",
            unit_price=Decimal("250.00"),
            requires_prescription=True,
        )
        self.inactive_med_a = Medication.objects.create(
            pharmacy=self.pharmacy_a,
            category=self.cat_a,
            name="Old Syrup",
            sku="OLD-100",
            unit_price=Decimal("100.00"),
            is_active=False,
        )
        self.med_b = Medication.objects.create(
            pharmacy=self.pharmacy_b,
            category=self.cat_b,
            name="Amoxicillin",
            sku="AMX-500",
            unit_price=Decimal("280.00"),
            requires_prescription=True,
        )

    def test_unauthenticated_cannot_browse_catalog(self):
        response = self.client.get(reverse("catalog:medication-list"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_cashier_reads_only_active_items_in_own_pharmacy_and_cannot_write(self):
        self.client.force_authenticate(user=self.cashier_a)
        list_resp = self.client.get(reverse("catalog:medication-list"))
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 1)
        self.assertEqual(list_resp.data["results"][0]["id"], self.med_a.id)

        create_resp = self.client.post(
            reverse("catalog:medication-list"),
            {
                "category": self.cat_a.id,
                "name": "Paracetamol",
                "sku": "PCM-500",
                "unit_price": "50.00",
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_cross_tenant_isolation_and_per_pharmacy_sku_uniqueness(self):
        self.client.force_authenticate(user=self.owner_a)

        # Cannot view or update Pharmacy B's medication
        cross_detail = self.client.get(
            reverse("catalog:medication-detail", args=[self.med_b.id])
        )
        self.assertEqual(cross_detail.status_code, status.HTTP_404_NOT_FOUND)

        # Cannot attach Pharmacy B's category to Pharmacy A's medication
        cross_fk = self.client.post(
            reverse("catalog:medication-list"),
            {
                "category": self.cat_b.id,
                "name": "Paracetamol",
                "sku": "PCM-500",
                "unit_price": "50.00",
            },
            format="json",
        )
        self.assertEqual(cross_fk.status_code, status.HTTP_400_BAD_REQUEST)

        # Spoofing pharmacy in payload is ignored; medication stays in Pharmacy A
        create_resp = self.client.post(
            reverse("catalog:medication-list"),
            {
                "pharmacy": self.pharmacy_b.id,
                "category": self.cat_a.id,
                "name": "Paracetamol",
                "brand_name": "Panadol",
                "generic_name": "Acetaminophen",
                "sku": "PCM-500",
                "strength": "500mg",
                "pack_size": "20 tablets",
                "unit_price": "50.00",
                "requires_prescription": False,
            },
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["pharmacy"], self.pharmacy_a.id)

        # Duplicate SKU in same pharmacy returns 400
        dup_sku = self.client.post(
            reverse("catalog:medication-list"),
            {
                "category": self.cat_a.id,
                "name": "Duplicate SKU",
                "sku": "PCM-500",
                "unit_price": "60.00",
            },
            format="json",
        )
        self.assertEqual(dup_sku.status_code, status.HTTP_400_BAD_REQUEST)

        # Filtering works within Pharmacy A only
        filter_resp = self.client.get(
            reverse("catalog:medication-list"),
            {"requires_prescription": "false", "q": "panadol"},
        )
        self.assertEqual(filter_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(filter_resp.data["count"], 1)
        self.assertEqual(filter_resp.data["results"][0]["sku"], "PCM-500")
