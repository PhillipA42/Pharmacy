from django.urls import reverse
from rest_framework.test import APITestCase

from pharmacies.models import Pharmacy


class PublicStorefrontCustomizationTests(APITestCase):
    def create_pharmacy(self, settings):
        return Pharmacy.objects.create(
            name="Theme Test Pharmacy",
            license_number="THEME-TEST-001",
            phone_number="+254700000001",
            address="1 Store Street",
            city="Nairobi",
            storefront_enabled=True,
            settings=settings,
        )

    def test_public_store_exposes_selected_theme_and_sections(self):
        pharmacy = self.create_pharmacy(
            {
                "storefront_theme": Pharmacy.StorefrontTheme.WELLNESS,
                "storefront_sections": {"categories": False, "services": True},
            }
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["theme"], Pharmacy.StorefrontTheme.WELLNESS)
        self.assertEqual(
            response.data["sections"],
            {"categories": False, "services": True},
        )

    def test_public_store_uses_safe_defaults_for_invalid_customization(self):
        pharmacy = self.create_pharmacy(
            {"storefront_theme": "unknown", "storefront_sections": "invalid"}
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["theme"], Pharmacy.StorefrontTheme.CARE)
        self.assertEqual(
            response.data["sections"],
            {"categories": True, "services": True},
        )
