from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthEndpointsTests(APITestCase):
    def test_pharmacy_owner_registration_creates_account_workspace_and_owner_membership(self):
        response = self.client.post(
            reverse("accounts:register-pharmacy"),
            {
                "owner_account": {
                    "email": "owner@newpharmacy.co.ke",
                    "password": "StrongPassword123!",
                    "first_name": "Amina",
                    "last_name": "Otieno",
                    "phone_number": "+254700000002",
                },
                "name": "New Pharmacy",
                "license_number": "PPB-NEW-001",
                "email": "info@newpharmacy.co.ke",
                "phone_number": "+254700000003",
                "address": "Kenyatta Avenue",
                "city": "Nairobi",
                "storefront_tagline": "Care close to home",
                "storefront_primary_color": "#123456",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        owner = User.objects.get(email="owner@newpharmacy.co.ke")
        pharmacy_id = response.data["pharmacy"]["id"]
        self.assertEqual(owner.role, User.Role.WORKSPACE_USER)
        self.assertTrue(owner.check_password("StrongPassword123!"))
        self.assertEqual(response.data["pharmacy"]["storefront_primary_color"], "#123456")
        self.assertTrue(
            owner.pharmacy_memberships.filter(
                pharmacy_id=pharmacy_id,
                role="OWNER",
                is_active=True,
            ).exists()
        )

        login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": owner.email, "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(login.data["workspaces"][0]["pharmacy_id"], pharmacy_id)

    def test_register_creates_customer_and_ignores_role_escalation(self):
        url = reverse("accounts:register")
        response = self.client.post(
            url,
            {
                "email": "patient@example.com",
                "password": "StrongPassword123!",
                "first_name": "Jane",
                "last_name": "Doe",
                "phone_number": "+254700000001",
                "role": User.Role.ADMIN,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="patient@example.com")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertTrue(user.check_password("StrongPassword123!"))

    def test_token_and_me_profile_flow(self):
        User.objects.create_user(
            email="pharmacist@example.com",
            password="StrongPassword123!",
            role=User.Role.PHARMACIST,
        )
        token_resp = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "pharmacist@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(token_resp.status_code, status.HTTP_200_OK)
        access = token_resp.data["access"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me_resp = self.client.get(reverse("accounts:me"))
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data["email"], "pharmacist@example.com")
        self.assertEqual(me_resp.data["role"], User.Role.PHARMACIST)

        patch_resp = self.client.patch(
            reverse("accounts:me"),
            {"first_name": "Alex", "role": User.Role.ADMIN},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["first_name"], "Alex")
        self.assertEqual(patch_resp.data["role"], User.Role.PHARMACIST)

    def test_platform_admin_user_management_and_workspace_login_claims(self):
        workspace_user = User.objects.create_user(
            email="owner@goodhealth.co.ke",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )

        # Workspace user with no assigned pharmacy cannot log in
        no_ws_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "owner@goodhealth.co.ke", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(no_ws_login.status_code, status.HTTP_401_UNAUTHORIZED)

        # Workspace user cannot access platform user list
        self.client.force_authenticate(user=workspace_user)
        forbidden = self.client.get(reverse("accounts:user-list"))
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Platform admin can log in and manage users
        platform_admin = User.objects.create_user(
            email="platform@medicare.co.ke",
            password="StrongPassword123!",
            role=User.Role.PLATFORM_ADMIN,
        )
        admin_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "platform@medicare.co.ke", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(admin_login.status_code, status.HTTP_200_OK)
        self.assertTrue(admin_login.data["user"]["is_platform_admin"])

        self.client.force_authenticate(user=platform_admin)
        list_resp = self.client.get(reverse("accounts:user-list"), {"role": "WORKSPACE_USER"})
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data["count"], 1)
        self.assertEqual(list_resp.data["results"][0]["email"], "owner@goodhealth.co.ke")
