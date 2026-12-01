from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from pharmacies.models import Pharmacy, PharmacyStaff

from .models import Notification
from .services import notify_staff, notify_user

User = get_user_model()


class NotificationApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="StrongPassword123!",
            role=User.Role.CUSTOMER,
        )
        self.n1 = notify_user(
            recipient=self.user,
            notification_type=Notification.Type.ORDER,
            title="Order Placed",
            message="Order #1 placed.",
        )
        self.n2 = notify_user(
            recipient=self.user,
            notification_type=Notification.Type.PAYMENT,
            title="Payment Confirmed",
            message="Payment received.",
        )
        self.other_n = notify_user(
            recipient=self.other_user,
            notification_type=Notification.Type.SYSTEM,
            title="Other",
            message="Private message",
        )

    def test_user_only_sees_own_notifications_and_can_mark_read(self):
        self.client.force_authenticate(user=self.user)

        count_resp = self.client.get(reverse("notifications:notification-unread-count"))
        self.assertEqual(count_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(count_resp.data["unread_count"], 2)

        list_resp = self.client.get(reverse("notifications:notification-list"))
        self.assertEqual(len(list_resp.data["results"]), 2)

        mark_one = self.client.post(
            reverse("notifications:notification-mark-read", args=[self.n1.id])
        )
        self.assertEqual(mark_one.status_code, status.HTTP_200_OK)
        self.assertTrue(mark_one.data["is_read"])

        mark_all = self.client.post(reverse("notifications:notification-mark-all-read"))
        self.assertEqual(mark_all.status_code, status.HTTP_200_OK)
        self.assertEqual(mark_all.data["updated"], 1)

        count_after = self.client.get(reverse("notifications:notification-unread-count"))
        self.assertEqual(count_after.data["unread_count"], 0)

    def test_staff_notifications_are_limited_to_the_target_pharmacy(self):
        pharmacy_a = Pharmacy.objects.create(
            name="Pharmacy A",
            license_number="PPB-NOTIFY-A",
            phone_number="+254700000001",
            address="Road A",
            city="Nairobi",
        )
        pharmacy_b = Pharmacy.objects.create(
            name="Pharmacy B",
            license_number="PPB-NOTIFY-B",
            phone_number="+254700000002",
            address="Road B",
            city="Nairobi",
        )
        PharmacyStaff.objects.create(
            pharmacy=pharmacy_a,
            user=self.user,
            role=PharmacyStaff.Role.PHARMACIST,
        )
        PharmacyStaff.objects.create(
            pharmacy=pharmacy_b,
            user=self.other_user,
            role=PharmacyStaff.Role.PHARMACIST,
        )

        created = notify_staff(
            pharmacy=pharmacy_a,
            notification_type=Notification.Type.INVENTORY,
            title="Stock alert",
            message="Low stock.",
        )

        self.assertEqual([notification.recipient_id for notification in created], [self.user.id])
