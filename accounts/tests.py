from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthEndpointsTests(APITestCase):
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
