from unittest.mock import patch

from django.urls import reverse
from rest_framework.test import APITestCase

from accounts.models import User
from .models import SymptomCheck


class PatternTests(APITestCase):
    url = reverse("symptom-checks")
    payload = {"symptoms": ["cough", "sore_throat", "runny_nose", "fever"], "warning_signs": False}

    def setUp(self):
        self.patient = User.objects.create_user(username="one", email="one@example.org", role="PATIENT")
        self.client.force_authenticate(self.patient)

    def post(self, **kwargs):
        return self.client.post(self.url, {**self.payload, **kwargs}, format="json")

    def test_history_private_and_opt_in(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["pattern"], "Influenza")
        self.assertFalse(SymptomCheck.objects.exists())
        self.assertEqual(self.post(save=True).status_code, 201)
        self.assertEqual(len(self.client.get(self.url).data), 1)
        other = User.objects.create_user(username="two", email="two@example.org", role="PATIENT")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get(self.url).data, [])
        for role in ["DOCTOR", "ADMIN"]:
            other.role = role
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.post().status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_abstention_and_validation(self):
        self.assertIsNone(self.post(symptoms=["fever"]).data["pattern"])
        for symptoms in ([], ["unrecognized"], ["rash", "rash"]):
            self.assertEqual(self.post(symptoms=symptoms).status_code, 400)
        self.assertEqual(self.post(patient=123).status_code, 400)
        self.assertEqual(self.post(warning_signs=True, save=True).status_code, 400)
        self.assertFalse(SymptomCheck.objects.exists())

    @patch("screening.views.load_model", side_effect=OSError("private path"))
    def test_artifact_failure(self, _):
        response = self.post(save=True)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private path", str(response.data))
        self.assertFalse(SymptomCheck.objects.exists())
