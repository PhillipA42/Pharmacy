from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from pharmacies.models import Pharmacy

User = get_user_model()


class AuthEndpointsTests(APITestCase):
    def test_owner_account_signup_precedes_authenticated_pharmacy_registration(self):
        account_response = self.client.post(
            reverse("accounts:register-owner"),
            {
                "email": "owner@newpharmacy.co.ke",
                "password": "StrongPassword123!",
                "first_name": "Amina",
                "last_name": "Otieno",
                "phone_number": "+254700000002",
            },
            format="json",
        )
        self.assertEqual(account_response.status_code, status.HTTP_201_CREATED)
        owner = User.objects.get(email="owner@newpharmacy.co.ke")
        self.assertEqual(owner.role, User.Role.WORKSPACE_USER)
        self.assertFalse(owner.pharmacy_memberships.exists())

        login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": owner.email, "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)
        self.assertEqual(login.data["workspaces"], [])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        # A pharmacy is created only after an explicit authenticated request.
        pharmacy_response = self.client.post(
            reverse("accounts:register-pharmacy"),
            {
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
        self.assertEqual(pharmacy_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(pharmacy_response.data["storefront_primary_color"], "#123456")
        self.assertTrue(owner.pharmacy_memberships.filter(pharmacy_id=pharmacy_response.data["id"], role="OWNER", is_active=True).exists())
        pharmacy = Pharmacy.objects.get(pk=pharmacy_response.data["id"])
        self.assertFalse(pharmacy.storefront_enabled)
        self.assertEqual(
            pharmacy.settings["storefront_theme"],
            Pharmacy.StorefrontTheme.PROFESSIONAL,
        )
        unpublished_store = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )
        self.assertEqual(unpublished_store.status_code, status.HTTP_404_NOT_FOUND)

        publish_response = self.client.patch(
            reverse("pharmacies:workspace-current"),
            {"storefront_enabled": True},
            format="json",
        )
        self.assertEqual(publish_response.status_code, status.HTTP_200_OK)
        published_store = self.client.get(
            reverse("storefront:storefront", kwargs={"slug": pharmacy.slug})
        )
        self.assertEqual(published_store.status_code, status.HTTP_200_OK)

        second_response = self.client.post(
            reverse("accounts:register-pharmacy"),
            {
                "name": "Second Pharmacy", "license_number": "PPB-NEW-002",
                "phone_number": "+254700000004", "address": "Kenyatta Avenue",
                "city": "Nairobi", "storefront_theme": "luxury",
            },
            format="json",
        )
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Pharmacy.objects.get(pk=second_response.data["id"]).settings[
                "storefront_theme"
            ],
            Pharmacy.StorefrontTheme.LUXURY,
        )
        third_response = self.client.post(
            reverse("accounts:register-pharmacy"),
            {
                "name": "Clinical Pharmacy",
                "license_number": "PPB-NEW-003",
                "phone_number": "+254700000005",
                "address": "Kenyatta Avenue",
                "city": "Nairobi",
                "storefront_theme": Pharmacy.StorefrontTheme.CLINICAL_CARE,
            },
            format="json",
        )
        self.assertEqual(third_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Pharmacy.objects.get(pk=third_response.data["id"]).settings[
                "storefront_theme"
            ],
            Pharmacy.StorefrontTheme.CLINICAL_CARE,
        )
        fourth_response = self.client.post(
            reverse("accounts:register-pharmacy"),
            {
                "name": "Digital Pharmacy",
                "license_number": "PPB-NEW-004",
                "phone_number": "+254700000006",
                "address": "Kenyatta Avenue",
                "city": "Nairobi",
                "storefront_theme": Pharmacy.StorefrontTheme.DIGITAL_PHARMACY,
            },
            format="json",
        )
        self.assertEqual(fourth_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            Pharmacy.objects.get(pk=fourth_response.data["id"]).settings[
                "storefront_theme"
            ],
            Pharmacy.StorefrontTheme.DIGITAL_PHARMACY,
        )
        self.assertEqual(owner.pharmacy_memberships.filter(is_active=True).count(), 4)

        owner_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": owner.email, "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(owner_login.status_code, status.HTTP_200_OK)
        self.assertEqual(len(owner_login.data["workspaces"]), 4)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {owner_login.data['access']}")
        memberships = self.client.get(reverse("pharmacies:workspace-mine"))
        self.assertEqual(memberships.status_code, status.HTTP_200_OK)
        self.assertEqual(len(memberships.data["results"]), 4)
        switched = self.client.get(
            reverse("pharmacies:workspace-current"),
            HTTP_X_PHARMACY_ID=second_response.data["id"],
        )
        self.assertEqual(switched.status_code, status.HTTP_200_OK)
        self.assertEqual(switched.data["id"], second_response.data["id"])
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

        bad_security_update = self.client.patch(
            reverse("accounts:me"),
            {"email": "alex@example.com", "current_password": "incorrect", "new_password": "NewVeryStrongPassword789!"},
            format="json",
        )
        self.assertEqual(bad_security_update.status_code, status.HTTP_400_BAD_REQUEST)
        security_update = self.client.patch(
            reverse("accounts:me"),
            {"email": "alex@example.com", "current_password": "StrongPassword123!", "new_password": "NewVeryStrongPassword789!"},
            format="json",
        )
        self.assertEqual(security_update.status_code, status.HTTP_200_OK)
        self.assertEqual(security_update.data["email"], "alex@example.com")
        user = User.objects.get(pk=security_update.data["id"])
        self.assertTrue(user.check_password("NewVeryStrongPassword789!"))
        old_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "pharmacist@example.com", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(old_login.status_code, status.HTTP_401_UNAUTHORIZED)
        new_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "alex@example.com", "password": "NewVeryStrongPassword789!"},
            format="json",
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)

    def test_platform_admin_user_management_and_workspace_login_claims(self):
        workspace_user = User.objects.create_user(
            email="owner@goodhealth.co.ke",
            password="StrongPassword123!",
            role=User.Role.WORKSPACE_USER,
        )

        # Workspace user can sign in before creating or joining a pharmacy.
        no_ws_login = self.client.post(
            reverse("accounts:token-obtain-pair"),
            {"email": "owner@goodhealth.co.ke", "password": "StrongPassword123!"},
            format="json",
        )
        self.assertEqual(no_ws_login.status_code, status.HTTP_200_OK)
        self.assertEqual(no_ws_login.data["workspaces"], [])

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
