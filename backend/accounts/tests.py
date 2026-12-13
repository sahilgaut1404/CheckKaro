from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class RegistrationTests(APITestCase):

    def setUp(self):
        self.url = "/api/auth/register"

        self.user_data = {
            "username": "sahil",
            "email": "sahil@example.com",
            "password": "SecurePass@123",
        }

    def test_user_can_register(self):
        response = self.client.post(
            self.url,
            self.user_data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(User.objects.count(), 1)

        user = User.objects.get(username="sahil")

        self.assertEqual(user.email, "sahil@example.com")
        self.assertTrue(user.check_password("SecurePass@123"))
        self.assertNotIn("password", response.data)

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user(**self.user_data)

        data = self.user_data.copy()
        data["email"] = "another@example.com"

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(**self.user_data)

        data = self.user_data.copy()
        data["username"] = "anotheruser"

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(User.objects.count(), 1)

    def test_invalid_email_is_rejected(self):
        data = self.user_data.copy()
        data["email"] = "invalid-email"

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(User.objects.count(), 0)

    def test_weak_password_is_rejected(self):
        data = self.user_data.copy()
        data["password"] = "123"

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(User.objects.count(), 0)

    def test_missing_fields_are_rejected(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(User.objects.count(), 0)

    def test_user_cannot_register_as_admin(self):
        data = self.user_data.copy()
        data["is_staff"] = True
        data["is_superuser"] = True

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        user = User.objects.get(username="sahil")

        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        


class LoginTests(APITestCase):

    def setUp(self):
        self.url = "/api/auth/login"

        self.user = User.objects.create_user(
            username="sahil",
            email="sahil@example.com",
            password="SecurePass@123",
        )

        self.credentials = {
            "username": "sahil",
            "password": "SecurePass@123",
        }

    def test_user_can_login(self):
        response = self.client.post(
            self.url,
            self.credentials,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertNotIn("password", response.data)

    def test_invalid_password_is_rejected(self):
        data = self.credentials.copy()
        data["password"] = "WrongPassword123"

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_nonexistent_user_is_rejected(self):
        data = self.credentials.copy()
        data["username"] = "unknownuser"

        response = self.client.post(
            self.url,
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_missing_credentials_are_rejected(self):
        response = self.client.post(
            self.url,
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()

        response = self.client.post(
            self.url,
            self.credentials,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )