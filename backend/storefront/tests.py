from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from urllib.parse import urlsplit

from django.urls import reverse
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from inventory.models import StockBatch
from orders.models import Order, OrderItem
from payments.models import MpesaAccount, Payment
from payments.mpesa import mpesa_callback_url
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
                "storefront_theme": Pharmacy.StorefrontTheme.CLINICAL_CARE,
                "storefront_sections": {
                    "categories": False,
                    "services": True,
                    "brands": False,
                    "editorial": True,
                },
                "storefront_details": {
                    "editorial_title": "A guide to everyday wellness",
                    "editorial_description": "Tips from the pharmacy.",
                    "editorial_url": "https://example.test/wellness",
                    "clinical_services": ["Health consultations", "Medical supplies"],
                },
            }
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["theme"], Pharmacy.StorefrontTheme.CLINICAL_CARE)
        self.assertEqual(
            response.data["sections"],
            {
                "categories": False,
                "services": True,
                "featured": True,
                "promotion": True,
                "bestsellers": True,
                "benefits": True,
                "brands": False,
                "editorial": True,
            },
        )
        self.assertEqual(response.data["details"]["opening_hours"], "")
        self.assertEqual(
            response.data["details"]["editorial_url"],
            "https://example.test/wellness",
        )
        self.assertEqual(
            response.data["details"]["clinical_services"],
            ["Health consultations", "Medical supplies"],
        )
        self.assertEqual(response.data["license_number"], pharmacy.license_number)
        self.assertFalse(response.data["mpesa_enabled"])

    def test_public_store_exposes_digital_pharmacy_theme(self):
        pharmacy = self.create_pharmacy(
            {"storefront_theme": Pharmacy.StorefrontTheme.DIGITAL_PHARMACY}
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["theme"], Pharmacy.StorefrontTheme.DIGITAL_PHARMACY
        )
        self.assertEqual(response.data["license_number"], pharmacy.license_number)

    def test_public_store_exposes_simple_starter_theme(self):
        pharmacy = self.create_pharmacy(
            {"storefront_theme": Pharmacy.StorefrontTheme.SIMPLE}
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["theme"], Pharmacy.StorefrontTheme.SIMPLE)

    def test_public_store_limits_configured_clinical_services(self):
        pharmacy = self.create_pharmacy(
            {
                "storefront_details": {
                    "clinical_services": [
                        "  Medication guidance  ",
                        "x" * 100,
                        None,
                        *[f"Service {index}" for index in range(10)],
                    ],
                },
            }
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        services = response.data["details"]["clinical_services"]
        self.assertEqual(len(services), 8)
        self.assertEqual(services[0], "Medication guidance")
        self.assertEqual(len(services[1]), 80)

    def test_public_store_uses_safe_defaults_for_invalid_customization(self):
        pharmacy = self.create_pharmacy(
            {
                "storefront_theme": "unknown",
                "storefront_sections": "invalid",
                "storefront_details": {
                    "opening_hours": "Mon-Sat, 8am-8pm",
                    "privacy_policy_url": "javascript:alert(1)",
                    "instagram_url": "https://instagram.com/example",
                },
            }
        )

        response = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["theme"], Pharmacy.StorefrontTheme.PROFESSIONAL
        )
        self.assertEqual(
            response.data["sections"],
            {
                "categories": True,
                "services": True,
                "featured": True,
                "promotion": True,
                "bestsellers": True,
                "benefits": True,
                "brands": True,
                "editorial": True,
            },
        )
        self.assertEqual(response.data["details"]["opening_hours"], "Mon-Sat, 8am-8pm")
        self.assertEqual(response.data["details"]["privacy_policy_url"], "")
        self.assertEqual(
            response.data["details"]["instagram_url"],
            "https://instagram.com/example",
        )

    def test_public_products_include_completed_order_popularity(self):
        pharmacy = self.create_pharmacy({})
        category = Category.objects.create(pharmacy=pharmacy, name="Vitamins")
        product = Medication.objects.create(
            pharmacy=pharmacy,
            category=category,
            name="Vitamin C",
            sku="VIT-C-001",
            unit_price=Decimal("100.00"),
        )
        completed_order = Order.objects.create(
            pharmacy=pharmacy,
            status=Order.Status.COMPLETED,
        )
        OrderItem.objects.create(
            order=completed_order,
            medication=product,
            quantity=2,
            unit_price=Decimal("100.00"),
            line_total=Decimal("200.00"),
        )
        pending_order = Order.objects.create(
            pharmacy=pharmacy,
            status=Order.Status.PENDING,
        )
        OrderItem.objects.create(
            order=pending_order,
            medication=product,
            quantity=1,
            unit_price=Decimal("100.00"),
            line_total=Decimal("100.00"),
        )

        response = self.client.get(
            reverse("storefront:products", kwargs={"slug": pharmacy.slug}),
            {"in_stock": "false"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["orders_count"], 1)

    @override_settings(
        MPESA_CALLBACK_URL="https://api.example.test/api/payments/mpesa/callback/"
    )
    @patch("payments.mpesa.urlopen")
    def test_mpesa_storefront_checkout_and_callback(self, mocked_urlopen):
        pharmacy = self.create_pharmacy({})
        category = Category.objects.create(pharmacy=pharmacy, name="Vitamins")
        product = Medication.objects.create(
            pharmacy=pharmacy,
            category=category,
            name="Vitamin C",
            sku="MPESA-VIT-C",
            unit_price=Decimal("100.00"),
        )
        StockBatch.objects.create(
            pharmacy=pharmacy,
            medication=product,
            batch_number="MPESA-BATCH-1",
            quantity=5,
            expiry_date=timezone.localdate() + timedelta(days=180),
        )
        MpesaAccount.objects.create(
            pharmacy=pharmacy,
            environment=MpesaAccount.Environment.SANDBOX,
            shortcode="174379",
            transaction_type=MpesaAccount.TransactionType.PAYBILL,
            consumer_key="test-consumer-key",
            consumer_secret="test-consumer-secret",
            passkey="test-passkey",
        )

        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return self.payload

        mocked_urlopen.side_effect = [
            FakeResponse(b'{"access_token":"sandbox-token"}'),
            FakeResponse(
                b'{"ResponseCode":"0","CheckoutRequestID":"checkout-123",'
                b'"MerchantRequestID":"merchant-123","CustomerMessage":"Prompt sent"}'
            ),
        ]
        checkout = self.client.post(
            reverse("storefront:order-create", kwargs={"slug": pharmacy.slug}),
            {
                "full_name": "Test Buyer",
                "email": "buyer@example.test",
                "phone_number": "+254712345678",
                "fulfillment": "PICKUP",
                "payment_method": Payment.Method.MPESA,
                "items": [{"medication": product.id, "quantity": 1}],
            },
            format="json",
        )

        self.assertEqual(checkout.status_code, 201, checkout.data)
        self.assertEqual(checkout.data["payment_status"], Payment.Status.PENDING)
        self.assertEqual(checkout.data["payment_method"], Payment.Method.MPESA)
        self.assertEqual(checkout.data["payment_message"], "Prompt sent")
        payment = Payment.objects.get(method=Payment.Method.MPESA)
        self.assertEqual(payment.provider_payload["checkout_request_id"], "checkout-123")

        public_store = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )
        self.assertTrue(public_store.data["mpesa_enabled"])
        self.assertNotIn("test-consumer-secret", str(public_store.data))

        callback_query = urlsplit(mpesa_callback_url(payment)).query
        callback_payload = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": "checkout-123",
                    "ResultCode": 0,
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": 100},
                            {"Name": "MpesaReceiptNumber", "Value": "AB123XYZ"},
                            {"Name": "PhoneNumber", "Value": 254712345678},
                        ]
                    },
                }
            }
        }
        callback_payload["Body"]["stkCallback"]["CallbackMetadata"]["Item"][0][
            "Value"
        ] = 99
        invalid_callback = self.client.post(
            f"{reverse('payments:mpesa-callback')}?{callback_query}",
            callback_payload,
            format="json",
        )
        self.assertEqual(invalid_callback.status_code, 400)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)

        callback_payload["Body"]["stkCallback"]["CallbackMetadata"]["Item"][0][
            "Value"
        ] = 100
        callback = self.client.post(
            f"{reverse('payments:mpesa-callback')}?{callback_query}",
            callback_payload,
            format="json",
        )

        self.assertEqual(callback.status_code, 200, callback.data)
        payment.refresh_from_db()
        payment.order.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        self.assertEqual(payment.transaction_reference, "AB123XYZ")
        self.assertEqual(payment.order.status, Order.Status.CONFIRMED)

        tracking = self.client.get(
            reverse(
                "storefront:order-track",
                kwargs={
                    "slug": pharmacy.slug,
                    "token": checkout.data["tracking_token"],
                },
            )
        )
        self.assertEqual(tracking.status_code, 200)
        self.assertEqual(tracking.data["payment_status"], Payment.Status.COMPLETED)
        self.assertEqual(tracking.data["payment_method"], Payment.Method.MPESA)
        self.assertEqual(tracking.data["currency"], "KES")
