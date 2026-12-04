from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

REGISTER_URL = reverse("user:create")
TOKEN_URL = reverse("user:token_obtain_pair")
ME_URL = reverse("user:manage")

PAYLOAD = {"email": "passenger@example.com", "password": "strongpass123"}


class PublicUserApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_creates_user_with_hashed_password(self):
        res = self.client.post(REGISTER_URL, PAYLOAD)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", res.data)
        user = get_user_model().objects.get(email=PAYLOAD["email"])
        self.assertTrue(user.check_password(PAYLOAD["password"]))
        self.assertFalse(user.is_staff)

    def test_register_cannot_make_user_staff(self):
        res = self.client.post(REGISTER_URL, {**PAYLOAD, "is_staff": True})

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        user = get_user_model().objects.get(email=PAYLOAD["email"])
        self.assertFalse(user.is_staff)

    def test_register_with_existing_email_fails(self):
        get_user_model().objects.create_user(**PAYLOAD)

        res = self.client.post(REGISTER_URL, PAYLOAD)

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_with_short_password_fails(self):
        res = self.client.post(
            REGISTER_URL, {"email": "a@example.com", "password": "123"}
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            get_user_model().objects.filter(email="a@example.com").exists()
        )

    def test_token_obtained_for_valid_credentials(self):
        get_user_model().objects.create_user(**PAYLOAD)

        res = self.client.post(TOKEN_URL, PAYLOAD)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)

    def test_token_not_issued_for_wrong_password(self):
        get_user_model().objects.create_user(**PAYLOAD)

        res = self.client.post(
            TOKEN_URL, {"email": PAYLOAD["email"], "password": "wrong"}
        )

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn("access", res.data)

    def test_me_requires_authentication(self):
        res = self.client.get(ME_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class PrivateUserApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(**PAYLOAD)
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_me_returns_profile(self):
        res = self.client.get(ME_URL)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["email"], PAYLOAD["email"])
        self.assertNotIn("password", res.data)

    def test_me_update_changes_password(self):
        res = self.client.patch(ME_URL, {"password": "brandnewpass1"})

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("brandnewpass1"))

    def test_me_post_not_allowed(self):
        res = self.client.post(ME_URL, {})

        self.assertEqual(res.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
