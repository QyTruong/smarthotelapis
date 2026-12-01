from django.urls import reverse
from rest_framework import status

from ..models import User
from .test_base import BaseAPITestCase


class RegistrationTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("register")
        self.payload = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "Str0ngPass!2024",
            "phone_number": "0901234567",
        }

    def test_register_success_creates_customer_with_hashed_password(self):
        res = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="newuser")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertNotEqual(user.password, self.payload["password"])
        self.assertTrue(user.check_password(self.payload["password"]))
        self.assertNotIn("password", res.data)

    def test_register_duplicate_username_is_rejected(self):
        payload = {**self.payload, "username": self.customer.username}
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", res.data)

    def test_register_duplicate_username_is_case_insensitive(self):
        payload = {**self.payload, "username": self.customer.username.upper()}
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", res.data)

    def test_register_duplicate_email_is_rejected(self):
        payload = {**self.payload, "email": self.customer.email.upper()}
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", res.data)

    def test_register_weak_password_is_rejected(self):
        payload = {**self.payload, "password": "12345"}
        res = self.client.post(self.url, payload, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", res.data)


class LoginTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("token_obtain_pair")

    def test_login_success_returns_tokens_and_custom_claims(self):
        res = self.client.post(
            self.url,
            {"username": self.customer.username, "password": "Str0ngPass!2024"},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)
        self.assertEqual(res.data["username"], self.customer.username)
        self.assertEqual(res.data["email"], self.customer.email)
        self.assertEqual(res.data["role"], User.Role.CUSTOMER)
        self.assertIsNone(res.data["avatar"])

    def test_login_wrong_password_returns_401(self):
        res = self.client.post(
            self.url,
            {"username": self.customer.username, "password": "wrong-password"},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_token_refresh_returns_new_access_token(self):
        login = self.client.post(
            self.url,
            {"username": self.customer.username, "password": "Str0ngPass!2024"},
            format="json",
        )
        res = self.client.post(
            reverse("token_refresh"),
            {"refresh": login.data["refresh"]},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)


class LogoutTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("auth_logout")
        login = self.client.post(
            reverse("token_obtain_pair"),
            {"username": self.customer.username, "password": "Str0ngPass!2024"},
            format="json",
        )
        self.refresh = login.data["refresh"]

    def test_logout_blacklists_refresh_token(self):
        self.authenticate(self.customer)
        res = self.client.post(self.url, {"refresh": self.refresh}, format="json")
        self.assertEqual(res.status_code, status.HTTP_205_RESET_CONTENT)

        self.unauthenticate()
        res = self.client.post(
            reverse("token_refresh"), {"refresh": self.refresh}, format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_without_refresh_token_returns_400(self):
        self.authenticate(self.customer)
        res = self.client.post(self.url, {}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_with_invalid_refresh_token_returns_400(self):
        self.authenticate(self.customer)
        res = self.client.post(self.url, {"refresh": "not-a-token"}, format="json")

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_requires_authentication(self):
        res = self.client.post(self.url, {"refresh": self.refresh}, format="json")

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class UserProfileTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("user_profile")

    def test_profile_requires_authentication(self):
        res = self.client.get(self.url)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_returns_current_user(self):
        self.authenticate(self.customer)
        res = self.client.get(self.url)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["username"], self.customer.username)
        self.assertEqual(res.data["role"], User.Role.CUSTOMER)

    def test_profile_update_updates_allowed_fields(self):
        self.authenticate(self.customer)
        res = self.client.patch(
            self.url,
            {"phone_number": "0999999999", "email": "changed@example.com"},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.phone_number, "0999999999")
        self.assertEqual(self.customer.email, "changed@example.com")

    def test_profile_update_cannot_change_role_or_username(self):
        self.authenticate(self.customer)
        res = self.client.patch(
            self.url,
            {"role": User.Role.MANAGER, "username": "hacked"},
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, User.Role.CUSTOMER)
        self.assertEqual(self.customer.username, "customer")

    def test_profile_update_password_is_hashed(self):
        self.authenticate(self.customer)
        res = self.client.patch(
            self.url, {"password": "NewStr0ngPass!2024"}, format="json"
        )

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.customer.refresh_from_db()
        self.assertTrue(self.customer.check_password("NewStr0ngPass!2024"))
