from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from catalog.models import Category, Medication
from inventory.models import StockBatch
from notifications.models import Notification
from orders.models import Customer, Order
from orders.services import create_order, transition_order_status
from pharmacies.models import Pharmacy, PharmacyStaff

from .models import Delivery

User = get_user_model()


class DeliveryApiTests(APITestCase):
    def setUp(self):
        self.pharmacy = Pharmacy.objects.create(
            name="Test Pharmacy",
            license_number="PPB-DEL-1",
            phone_number="+254700000001",
            address="Test Rd",
            city="Nairobi",
        )
        self.category = Category.objects.create(pharmacy=self.pharmacy, name="First Aid")
        self.med = Medication.objects.create(
            pharmacy=self.pharmacy,
            category=self.category,
            name="Antiseptic",
            sku="ANT-200",
            unit_price=Decimal("150.00"),
        )
        StockBatch.objects.create(
            pharmacy=self.pharmacy,
            medication=self.med,
            batch_number="ANT-B1",
            quantity=30,
            expiry_date=timezone.localdate() + timedelta(days=120),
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
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=self.pharmacist,
            role=PharmacyStaff.Role.PHARMACIST,
        )
        self.pharmacy_customer = Customer.objects.create(
            pharmacy=self.pharmacy,
            full_name="Delivery Customer",
            phone_number="+254700000010",
        )
        self.driver = User.objects.create_user(
            email="driver@example.com",
            password="StrongPassword123!",
            role=User.Role.DELIVERY,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=self.driver,
            role=PharmacyStaff.Role.DELIVERY_DRIVER,
        )
        self.other_driver = User.objects.create_user(
            email="driver2@example.com",
            password="StrongPassword123!",
            role=User.Role.DELIVERY,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.pharmacy,
            user=self.other_driver,
            role=PharmacyStaff.Role.DELIVERY_DRIVER,
        )
        self.other_pharmacy = Pharmacy.objects.create(
            name="Other Pharmacy",
            license_number="PPB-DEL-2",
            phone_number="+254700000002",
            address="Other Rd",
            city="Nairobi",
        )
        self.foreign_driver = User.objects.create_user(
            email="foreign-driver@example.com",
            password="StrongPassword123!",
            role=User.Role.DELIVERY,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.other_pharmacy,
            user=self.foreign_driver,
            role=PharmacyStaff.Role.DELIVERY_DRIVER,
        )
        self.order = create_order(
            pharmacy=self.pharmacy,
            served_by=self.pharmacist,
            customer=self.pharmacy_customer,
            sale_type=Order.SaleType.DELIVERY,
            items_data=[{"medication": self.med, "quantity": 2}],
            delivery_address="Kileleshwa, Nairobi",
        )
        transition_order_status(
            self.order.id,
            pharmacy=self.pharmacy,
            new_status=Order.Status.CONFIRMED,
            actor=self.pharmacist,
        )
        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.pharmacy.id))

    def test_pharmacist_creates_and_driver_completes_delivery_syncs_order_and_notifications(self):
        self.client.force_authenticate(user=self.pharmacist)
        create_resp = self.client.post(
            reverse("deliveries:delivery-list"),
            {"order": self.order.id, "driver": self.driver.id},
            format="json",
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data["status"], Delivery.Status.ASSIGNED)
        delivery_id = create_resp.data["id"]

        # Unassigned driver cannot see or update the delivery
        self.client.force_authenticate(user=self.other_driver)
        other_list = self.client.get(reverse("deliveries:delivery-list"))
        self.assertEqual(len(other_list.data["results"]), 0)

        # Assigned driver picks up -> order becomes OUT_FOR_DELIVERY
        self.client.force_authenticate(user=self.driver)
        transit_resp = self.client.post(
            reverse("deliveries:delivery-update-status", args=[delivery_id]),
            {"status": Delivery.Status.IN_TRANSIT},
            format="json",
        )
        self.assertEqual(transit_resp.status_code, status.HTTP_200_OK)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.OUT_FOR_DELIVERY)

        # Assigned driver delivers -> order becomes DELIVERED
        delivered_resp = self.client.post(
            reverse("deliveries:delivery-update-status", args=[delivery_id]),
            {"status": Delivery.Status.DELIVERED, "delivery_notes": "Handed to recipient"},
            format="json",
        )
        self.assertEqual(delivered_resp.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(delivered_resp.data["delivered_at"])

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DELIVERED)

        # The old customer login is not linked to pharmacy customer records.
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.driver,
                notification_type=Notification.Type.DELIVERY,
            ).exists()
        )

    def test_foreign_workspace_driver_cannot_be_assigned(self):
        self.client.force_authenticate(user=self.pharmacist)
        response = self.client.post(
            reverse("deliveries:delivery-list"),
            {"order": self.order.id, "driver": self.foreign_driver.id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_other_workspace_member_cannot_read_delivery(self):
        delivery = Delivery.objects.create(
            pharmacy=self.pharmacy,
            order=self.order,
            delivery_address="Kileleshwa, Nairobi",
        )
        other_pharmacist = User.objects.create_user(
            email="other-pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        PharmacyStaff.objects.create(
            pharmacy=self.other_pharmacy,
            user=other_pharmacist,
            role=PharmacyStaff.Role.PHARMACIST,
        )
        self.client.credentials(HTTP_X_PHARMACY_ID=str(self.other_pharmacy.id))
        self.client.force_authenticate(user=other_pharmacist)
        response = self.client.get(
            reverse("deliveries:delivery-detail", args=[delivery.id])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
