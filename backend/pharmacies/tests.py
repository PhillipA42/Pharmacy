from django.contrib.auth import get_user_model
from decimal import Decimal
import json
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from notifications.models import Notification
from orders.models import Customer, Order
from payments.models import Payment

from .models import Pharmacy, PharmacyStaff

User = get_user_model()


class PharmacySaaSWorkspaceTests(APITestCase):
    def setUp(self):
        self.platform_admin = User.objects.create_user(
            email="platform@medicare.co.ke",
            password="StrongPassword123!",
            role=User.Role.PLATFORM_ADMIN,
        )
        self.other_user = User.objects.create_user(
            email="outsider@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )

    def test_platform_owner_provisions_pharmacy_and_owner_accesses_workspace(self):
        # Non-platform-admin cannot provision a pharmacy
        self.client.force_authenticate(user=self.other_user)
        forbidden = self.client.post(
            reverse("pharmacies:platform-pharmacy-list"),
            {
                "name": "Unauthorized Pharmacy",
                "license_number": "PPB-0001",
                "phone_number": "+254700000001",
                "address": "Moi Ave",
                "city": "Nairobi",
            },
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Platform owner provisions Pharmacy A + its owner account
        self.client.force_authenticate(user=self.platform_admin)
        provision_resp = self.client.post(
            reverse("pharmacies:platform-pharmacy-list"),
            {
                "name": "CarePlus Pharmacy",
                "license_number": "PPB-CARE-001",
                "email": "info@careplus.co.ke",
                "phone_number": "+254711223344",
                "address": "Westlands Rd",
                "city": "Nairobi",
                "county": "Nairobi",
                "settings": {"currency": "KES", "low_stock_threshold": 15},
                "owner_details": {
                    "email": "owner@careplus.co.ke",
                    "password": "StrongPassword123!",
                    "first_name": "Grace",
                    "last_name": "Njeri",
                },
            },
            format="json",
        )
        self.assertEqual(provision_resp.status_code, status.HTTP_201_CREATED)
        pharmacy_a_id = provision_resp.data["id"]
        self.assertEqual(provision_resp.data["status"], Pharmacy.Status.ACTIVE)

        owner_a = User.objects.get(email="owner@careplus.co.ke")
        self.assertEqual(owner_a.role, User.Role.WORKSPACE_USER)
        self.assertTrue(
            PharmacyStaff.objects.filter(
                pharmacy_id=pharmacy_a_id,
                user=owner_a,
                role=PharmacyStaff.Role.OWNER,
                is_active=True,
            ).exists()
        )
        self.assertTrue(Notification.objects.filter(recipient=owner_a).exists())

        # Owner logs in and receives workspace list in JWT payload
        self.client.force_authenticate(user=None)
        login_resp = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "owner@careplus.co.ke", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        self.assertFalse(login_resp.data["user"]["is_platform_admin"])
        self.assertEqual(len(login_resp.data["workspaces"]), 1)
        self.assertEqual(login_resp.data["workspaces"][0]["pharmacy_id"], pharmacy_a_id)

        # Owner accesses and updates their workspace profile
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}")
        current_resp = self.client.get(reverse("pharmacies:workspace-current"))
        self.assertEqual(current_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(current_resp.data["name"], "CarePlus Pharmacy")

        patch_resp = self.client.patch(
            reverse("pharmacies:workspace-current"),
            {
                "city": "Mombasa",
                "settings": json.dumps({
                    "currency": "KES",
                    "tax_rate": 16,
                    "storefront_theme": "clinical",
                    "storefront_sections": {"categories": True, "services": False},
                }),
            },
            format="multipart",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["city"], "Mombasa")
        self.assertEqual(patch_resp.data["settings"]["storefront_theme"], "clinical")


    def test_platform_usage_and_activity_are_admin_only_and_report_workspace_operations(self):
        owner = User.objects.create_user(
            email="metrics-owner@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        pharmacy = Pharmacy.objects.create(
            name="Metrics Pharmacy",
            owner=owner,
            license_number="PPB-METRICS-1",
            phone_number="+254700000099",
            address="Metrics Rd",
            city="Nairobi",
            created_by=self.platform_admin,
        )
        PharmacyStaff.objects.create(
            pharmacy=pharmacy,
            user=owner,
            role=PharmacyStaff.Role.OWNER,
        )
        customer = Customer.objects.create(
            pharmacy=pharmacy,
            full_name="Private Customer Name",
        )
        order = Order.objects.create(
            pharmacy=pharmacy,
            customer=customer,
            served_by=owner,
            status=Order.Status.COMPLETED,
            total_amount=Decimal("1250.00"),
        )
        Payment.objects.create(
            pharmacy=pharmacy,
            order=order,
            customer=customer,
            recorded_by=owner,
            amount=Decimal("1250.00"),
            method=Payment.Method.CASH,
            status=Payment.Status.COMPLETED,
        )
        self.client.force_authenticate(user=owner)
        report = self.client.get(reverse("pharmacies:workspace-report"), {"days": 30})
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data["order_count"], 1)
        self.assertEqual(report.data["completed_order_count"], 1)
        self.assertEqual(Decimal(report.data["paid_revenue"]), Decimal("1250.00"))
        self.assertEqual(report.data["customer_count"], 1)

        self.client.force_authenticate(user=self.platform_admin)
        usage = self.client.get(
            reverse("pharmacies:platform-pharmacy-usage", args=[pharmacy.id])
        )
        self.assertEqual(usage.status_code, status.HTTP_200_OK)
        self.assertEqual(usage.data["staff_count"], 1)
        self.assertEqual(usage.data["customer_count"], 1)
        self.assertEqual(usage.data["sales_count"], 1)
        self.assertEqual(usage.data["completed_payment_count"], 1)
        self.assertEqual(Decimal(usage.data["gross_revenue"]), Decimal("1250.00"))
        self.assertIsNotNone(usage.data["last_activity_at"])

        activity = self.client.get(
            reverse("pharmacies:platform-pharmacy-activity", args=[pharmacy.id]),
            {"limit": 10},
        )
        self.assertEqual(activity.status_code, status.HTTP_200_OK)
        event_types = {event["event_type"] for event in activity.data}
        self.assertTrue({"SALE", "PAYMENT", "STAFF", "WORKSPACE"}.issubset(event_types))
        self.assertNotIn(
            "Private Customer Name",
            " ".join(event["description"] for event in activity.data),
        )

        analytics = self.client.get(reverse("pharmacies:platform-analytics"))
        self.assertEqual(analytics.status_code, status.HTTP_200_OK)
        self.assertEqual(analytics.data["total_customers"], 1)
        self.assertEqual(analytics.data["total_sales"], 1)
        self.assertEqual(Decimal(analytics.data["gross_revenue"]), Decimal("1250.00"))

        self.client.force_authenticate(user=self.other_user)
        forbidden = self.client.get(
            reverse("pharmacies:platform-pharmacy-usage", args=[pharmacy.id])
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

    def test_cross_tenant_isolation_multi_workspace_header_and_suspension(self):
        owner_a = User.objects.create_user(
            email="ownera@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        cashier_a = User.objects.create_user(
            email="cashier@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        pharmacy_a = Pharmacy.objects.create(
            name="Alpha Pharmacy",
            owner=owner_a,
            license_number="PPB-A-1",
            phone_number="+254700000011",
            address="Road A",
            city="Nairobi",
            created_by=self.platform_admin,
        )
        PharmacyStaff.objects.create(
            pharmacy=pharmacy_a, user=owner_a, role=PharmacyStaff.Role.OWNER
        )
        PharmacyStaff.objects.create(
            pharmacy=pharmacy_a, user=cashier_a, role=PharmacyStaff.Role.CASHIER
        )

        pharmacy_b = Pharmacy.objects.create(
            name="Beta Pharmacy",
            owner=self.other_user,
            license_number="PPB-B-1",
            phone_number="+254700000022",
            address="Road B",
            city="Kisumu",
            created_by=self.platform_admin,
        )
        PharmacyStaff.objects.create(
            pharmacy=pharmacy_b, user=self.other_user, role=PharmacyStaff.Role.OWNER
        )

        # Cashier can GET current workspace, but cannot PATCH workspace settings
        self.client.force_authenticate(user=cashier_a)
        cashier_get = self.client.get(reverse("pharmacies:workspace-current"))
        self.assertEqual(cashier_get.status_code, status.HTTP_200_OK)
        cashier_patch = self.client.patch(
            reverse("pharmacies:workspace-current"),
            {"name": "Hacked"},
            format="json",
        )
        self.assertEqual(cashier_patch.status_code, status.HTTP_403_FORBIDDEN)

        # Owner A cannot access Pharmacy B by spoofing X-Pharmacy-ID
        self.client.force_authenticate(user=owner_a)
        spoof_resp = self.client.get(
            reverse("pharmacies:workspace-current"),
            HTTP_X_PHARMACY_ID=str(pharmacy_b.id),
        )
        self.assertEqual(spoof_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Multi-workspace user must supply X-Pharmacy-ID when assigned to 2 pharmacies
        PharmacyStaff.objects.create(
            pharmacy=pharmacy_b, user=owner_a, role=PharmacyStaff.Role.PHARMACIST
        )
        ambiguous_resp = self.client.get(reverse("pharmacies:workspace-current"))
        self.assertEqual(ambiguous_resp.status_code, status.HTTP_403_FORBIDDEN)

        scoped_b = self.client.get(
            reverse("pharmacies:workspace-current"),
            HTTP_X_PHARMACY_ID=str(pharmacy_b.id),
        )
        self.assertEqual(scoped_b.status_code, status.HTTP_200_OK)
        self.assertEqual(scoped_b.data["id"], pharmacy_b.id)

        # Platform owner suspends Pharmacy A -> access via X-Pharmacy-ID A is blocked
        self.client.force_authenticate(user=self.platform_admin)
        suspend_resp = self.client.post(
            reverse("pharmacies:platform-pharmacy-suspend", args=[pharmacy_a.id]),
            {"reason": "Subscription overdue"},
            format="json",
        )
        self.assertEqual(suspend_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(suspend_resp.data["status"], Pharmacy.Status.SUSPENDED)

        self.client.force_authenticate(user=owner_a)
        blocked_a = self.client.get(
            reverse("pharmacies:workspace-current"),
            HTTP_X_PHARMACY_ID=str(pharmacy_a.id),
        )
        self.assertEqual(blocked_a.status_code, status.HTTP_403_FORBIDDEN)

        # Cashier A whose only workspace is suspended cannot log in
        self.client.force_authenticate(user=None)
        cashier_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "cashier@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(cashier_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # Platform owner analytics reflects active/suspended counts
        self.client.force_authenticate(user=self.platform_admin)
        analytics = self.client.get(reverse("pharmacies:platform-analytics"))
        self.assertEqual(analytics.status_code, status.HTTP_200_OK)
        self.assertEqual(analytics.data["total_pharmacies"], 2)
        self.assertEqual(analytics.data["active_pharmacies"], 1)
        self.assertEqual(analytics.data["suspended_pharmacies"], 1)

        # Reactivate restores access
        reactivate = self.client.post(
            reverse("pharmacies:platform-pharmacy-activate", args=[pharmacy_a.id])
        )
        self.assertEqual(reactivate.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=owner_a)
        restored = self.client.get(
            reverse("pharmacies:workspace-current"),
            HTTP_X_PHARMACY_ID=str(pharmacy_a.id),
        )
        self.assertEqual(restored.status_code, status.HTTP_200_OK)

    def test_workspace_owner_staff_management_and_cross_tenant_isolation(self):
        owner_a = User.objects.create_user(
            email="ownera2@example.com",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )
        pharmacy_a = Pharmacy.objects.create(
            name="Sunrise Pharmacy",
            owner=owner_a,
            license_number="PPB-SUN-1",
            phone_number="+254700000111",
            address="Ngong Rd",
            city="Nairobi",
            created_by=self.platform_admin,
        )
        owner_membership = PharmacyStaff.objects.create(
            pharmacy=pharmacy_a, user=owner_a, role=PharmacyStaff.Role.OWNER
        )
        pharmacy_b = Pharmacy.objects.create(
            name="Moonlight Pharmacy",
            owner=self.other_user,
            license_number="PPB-MOON-1",
            phone_number="+254700000222",
            address="Kenyatta Ave",
            city="Nakuru",
            created_by=self.platform_admin,
        )
        staff_b = PharmacyStaff.objects.create(
            pharmacy=pharmacy_b,
            user=self.other_user,
            role=PharmacyStaff.Role.OWNER,
        )

        # Owner A adds a new cashier (creates WORKSPACE_USER + PharmacyStaff)
        self.client.force_authenticate(user=owner_a)
        add_resp = self.client.post(
            reverse("pharmacies:workspace-staff-list"),
            {
                "email": "cashier@sunrise.co.ke",
                "password": "StrongPassword123!",
                "first_name": "Peter",
                "last_name": "Otieno",
                "role": PharmacyStaff.Role.CASHIER,
            },
            format="json",
        )
        self.assertEqual(add_resp.status_code, status.HTTP_201_CREATED)
        staff_id = add_resp.data["id"]

        # Owner A updates staff role and active status
        patch_resp = self.client.patch(
            reverse("pharmacies:workspace-staff-detail", args=[staff_id]),
            {"role": PharmacyStaff.Role.INVENTORY_MANAGER},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["role"], PharmacyStaff.Role.INVENTORY_MANAGER)

        # Owner A cannot deactivate their own OWNER membership
        owner_patch = self.client.patch(
            reverse("pharmacies:workspace-staff-detail", args=[owner_membership.id]),
            {"is_active": False},
            format="json",
        )
        self.assertEqual(owner_patch.status_code, status.HTTP_400_BAD_REQUEST)

        # Owner A cannot add platform admin as staff
        admin_staff = self.client.post(
            reverse("pharmacies:workspace-staff-list"),
            {
                "email": self.platform_admin.email,
                "role": PharmacyStaff.Role.PHARMACIST,
            },
            format="json",
        )
        self.assertEqual(admin_staff.status_code, status.HTTP_400_BAD_REQUEST)

        # Owner A cannot access Pharmacy B staff by ID
        cross_get = self.client.get(
            reverse("pharmacies:workspace-staff-detail", args=[staff_b.id])
        )
        self.assertEqual(cross_get.status_code, status.HTTP_404_NOT_FOUND)

        # Non-owner staff cannot manage workspace staff
        staff_user = User.objects.get(email="cashier@sunrise.co.ke")
        self.client.force_authenticate(user=staff_user)
        forbidden = self.client.get(reverse("pharmacies:workspace-staff-list"))
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)
