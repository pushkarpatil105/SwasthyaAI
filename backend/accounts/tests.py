"""Phase 1 authentication and role-based access tests."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationTests(APITestCase):
    """Verify registration, login, JWT cookie refresh, logout, and role permissions."""

    def setUp(self):
        self.register_url = reverse("auth-register")
        self.login_url = reverse("auth-login")
        self.refresh_url = reverse("auth-token-refresh")
        self.logout_url = reverse("auth-logout")
        self.me_url = reverse("auth-me")
        self.patient_ping_url = reverse("role-check-patient")
        self.doctor_ping_url = reverse("role-check-doctor")
        self.verified_doctor_ping_url = reverse("role-check-verified-doctor")
        self.admin_ping_url = reverse("role-check-admin")

    def _patient_payload(self, email="patient@example.com", username="patient1"):
        return {
            "username": username,
            "email": email,
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
            "first_name": "Asha",
            "last_name": "Rao",
            "role": "PATIENT",
        }

    def _doctor_payload(self, email="doctor@example.com", username="doctor1"):
        return {
            "username": username,
            "email": email,
            "password": "StrongPass123!",
            "password_confirm": "StrongPass123!",
            "first_name": "Dr. Vikram",
            "last_name": "Mehta",
            "role": "DOCTOR",
        }

    def test_patient_registration_succeeds(self):
        res = self.client.post(self.register_url, self._patient_payload(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", res.data)
        self.assertIn("refresh_token", res.cookies)
        self.assertEqual(res.data["user"]["role"], User.Role.PATIENT)
        self.assertTrue(res.data["user"]["is_verified"])

    def test_doctor_registration_starts_unverified(self):
        res = self.client.post(self.register_url, self._doctor_payload(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["user"]["role"], User.Role.DOCTOR)
        self.assertFalse(res.data["user"]["is_verified"])

    def test_duplicate_email_is_rejected(self):
        self.client.post(self.register_url, self._patient_payload(), format="json")
        dup = self._patient_payload(username="patient2")
        res = self.client.post(self.register_url, dup, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", res.data)

    def test_cannot_self_assign_admin_role(self):
        payload = self._patient_payload(email="hacker@example.com", username="hacker")
        payload["role"] = "ADMIN"
        res = self.client.post(self.register_url, payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", res.data)
        self.assertFalse(User.objects.filter(email="hacker@example.com").exists())

    def test_login_with_valid_credentials(self):
        self.client.post(self.register_url, self._patient_payload(), format="json")
        res = self.client.post(
            self.login_url,
            {"email": "patient@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn("access", res.data)
        self.assertIn("refresh_token", res.cookies)

    def test_login_with_invalid_credentials_rejected(self):
        self.client.post(self.register_url, self._patient_payload(), format="json")
        res = self.client.post(
            self.login_url,
            {"email": "patient@example.com", "password": "WrongPassword999!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn("access", res.data)

    def test_protected_endpoint_requires_authentication(self):
        res = self.client.get(self.me_url)
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_role_based_permissions(self):
        # Register patient and check patient vs doctor vs admin routes
        p_res = self.client.post(self.register_url, self._patient_payload(), format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {p_res.data['access']}")

        self.assertEqual(self.client.get(self.me_url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(self.patient_ping_url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(self.doctor_ping_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.admin_ping_url).status_code, status.HTTP_403_FORBIDDEN)

        # Register unverified doctor: allowed on doctor route, blocked on verified-doctor & patient/admin routes
        d_res = self.client.post(self.register_url, self._doctor_payload(), format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {d_res.data['access']}")

        self.assertEqual(self.client.get(self.doctor_ping_url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get(self.verified_doctor_ping_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.patient_ping_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.admin_ping_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_refresh_cookie_and_logout_blacklist(self):
        self.client.post(self.register_url, self._patient_payload(), format="json")
        refresh_res = self.client.post(self.refresh_url)
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_res.data)

        logout_res = self.client.post(self.logout_url)
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)

        # Refresh after logout should fail
        after_logout = self.client.post(self.refresh_url)
        self.assertEqual(after_logout.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_refresh_rotation_and_me_access(self):
        reg = self.client.post(self.register_url, self._patient_payload(), format="json")
        old_cookie = reg.cookies["refresh_token"].value

        # First refresh rotates cookie and returns valid access token for /me/
        r1 = self.client.post(self.refresh_url)
        self.assertEqual(r1.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r1.data['access']}")
        me = self.client.get(self.me_url)
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.data["role"], "PATIENT")

        # Reusing old rotated refresh token is rejected
        self.client.cookies["refresh_token"] = old_cookie
        r2 = self.client.post(self.refresh_url)
        self.assertEqual(r2.status_code, status.HTTP_401_UNAUTHORIZED)
