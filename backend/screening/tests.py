"""Tests for Phase 4 dengue ML screening API, history, permissions, and actual inference."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from screening.models import DengueScreeningAssessment
from screening.services.dengue_predictor import (
    ScreeningServiceUnavailableError,
    run_dengue_screening,
)

User = get_user_model()


def _valid_payload(**overrides):
    data = {
        "Age": 28,
        "Gender": "Male",
        "Fever_Duration_Days": 5,
        "Body_Temperature_C": 39.2,
        "Systolic_BP": 105,
        "Diastolic_BP": 70,
        "Headache": 1,
        "Retro_Orbital_Pain": 1,
        "Muscle_Pain": 1,
        "Joint_Pain": 1,
        "Skin_Rash": 1,
        "Nausea_Vomiting": 1,
        "Abdominal_Pain": 0,
        "Fatigue": 1,
        "Bleeding_Gums_Nose": 0,
        "Cough": 0,
        "Sore_Throat_Runny_Nose": 0,
        "Diarrhea": 0,
        "Chills": 1,
        "Persistent_Vomiting": 0,
        "Mosquito_Exposure": 1,
    }
    data.update(overrides)
    return data


class DengueScreeningAPITests(APITestCase):
    """API, permission, validation, history, and real-inference tests."""

    def setUp(self):
        self.patient1 = User.objects.create_user(
            username="p1",
            email="p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.patient2 = User.objects.create_user(
            username="p2",
            email="p2@example.com",
            password="StrongPassword123!",
            first_name="Ravi",
            last_name="Kumar",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doctor = User.objects.create_user(
            username="d1",
            email="d1@example.com",
            password="StrongPassword123!",
            first_name="Dr",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        self.admin = User.objects.create_user(
            username="a1",
            email="a1@example.com",
            password="StrongPassword123!",
            first_name="Admin",
            last_name="User",
            role=User.Role.ADMIN,
            is_staff=True,
            is_verified=True,
        )

        self.predict_url = reverse("dengue-predict")
        self.history_url = reverse("dengue-history")

    def test_unauthenticated_user_cannot_access_predict_or_history(self):
        self.assertEqual(
            self.client.post(self.predict_url, _valid_payload(), format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(self.history_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_non_patient_roles_denied(self):
        for non_patient in (self.doctor, self.admin):
            self.client.force_authenticate(user=non_patient)
            self.assertEqual(
                self.client.post(self.predict_url, _valid_payload(), format="json").status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.get(self.history_url).status_code,
                status.HTTP_403_FORBIDDEN,
            )

    def test_missing_invalid_and_extra_fields_rejected(self):
        self.client.force_authenticate(user=self.patient1)

        # Missing required feature
        missing = _valid_payload()
        del missing["Retro_Orbital_Pain"]
        self.assertEqual(
            self.client.post(self.predict_url, missing, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Out-of-range age
        self.assertEqual(
            self.client.post(self.predict_url, _valid_payload(Age=150), format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Invalid BP ordering
        self.assertEqual(
            self.client.post(
                self.predict_url,
                _valid_payload(Systolic_BP=80, Diastolic_BP=90),
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Extra unexpected field (e.g. attempting to pass model path)
        extra = _valid_payload(model_path="/etc/passwd")
        self.assertEqual(
            self.client.post(self.predict_url, extra, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    @patch("screening.views.run_dengue_screening")
    def test_valid_prediction_persists_and_formats_response(self, mock_run):
        mock_run.return_value = {
            "prediction_label": "Elevated Screening Estimate (Prompt Medical Evaluation Advised)",
            "risk_level": "High",
            "probability_percent": 82.5,
            "model_identifier": "dengue_LogisticRegression_v1",
            "disclaimer": "Experimental screening disclaimer.",
            "emergency_warning": "Seek urgent care for warning signs.",
        }

        self.client.force_authenticate(user=self.patient1)
        res = self.client.post(self.predict_url, _valid_payload(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("assessment_id", res.data)
        self.assertEqual(res.data["risk_level"], "High")
        self.assertEqual(res.data["probability_percent"], 82.5)
        self.assertIn("disclaimer", res.data)
        self.assertIn("emergency_warning", res.data)
        self.assertIn("created_at", res.data)
        self.assertEqual(DengueScreeningAssessment.objects.filter(patient=self.patient1).count(), 1)

    @patch("screening.views.run_dengue_screening")
    def test_model_loading_failure_returns_503_safely(self, mock_run):
        mock_run.side_effect = ScreeningServiceUnavailableError(
            "Dengue screening service is temporarily unavailable."
        )
        self.client.force_authenticate(user=self.patient1)
        res = self.client.post(self.predict_url, _valid_payload(), format="json")
        self.assertEqual(res.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn("joblib", str(res.data).lower())
        self.assertNotIn("traceback", str(res.data).lower())

    @patch("screening.views.run_dengue_screening")
    def test_history_isolation_and_descending_order(self, mock_run):
        mock_run.return_value = {
            "prediction_label": "Low Screening Estimate (Not a Rule-Out)",
            "risk_level": "Low",
            "probability_percent": 12.0,
            "model_identifier": "dengue_LogisticRegression_v1",
            "disclaimer": "Disclaimer",
            "emergency_warning": "Emergency",
        }

        self.client.force_authenticate(user=self.patient1)
        first = self.client.post(self.predict_url, _valid_payload(Age=22), format="json")
        second = self.client.post(self.predict_url, _valid_payload(Age=30), format="json")

        # Patient 2 creates one assessment
        self.client.force_authenticate(user=self.patient2)
        self.client.post(self.predict_url, _valid_payload(Age=45), format="json")

        # Patient 1 sees only their 2 assessments, newest first
        self.client.force_authenticate(user=self.patient1)
        hist = self.client.get(self.history_url)
        self.assertEqual(hist.status_code, status.HTTP_200_OK)
        self.assertEqual(len(hist.data), 2)
        self.assertEqual(hist.data[0]["id"], second.data["assessment_id"])
        self.assertEqual(hist.data[1]["id"], first.data["assessment_id"])

    def test_actual_model_loading_and_inference(self):
        """Verify the real saved joblib pipeline loads and runs end-to-end."""
        result = run_dengue_screening(
            _valid_payload(Body_Temperature_C=None, Systolic_BP=None, Diastolic_BP=None)
        )
        self.assertIn(result["risk_level"], {"Low", "Moderate", "High"})
        self.assertGreaterEqual(result["probability_percent"], 0.0)
        self.assertLessEqual(result["probability_percent"], 100.0)
        self.assertTrue(result["disclaimer"])
        self.assertTrue(result["emergency_warning"])
