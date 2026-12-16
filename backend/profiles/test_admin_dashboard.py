"""Tests for Phase 10 Admin Dashboard APIs (overview, doctors, patients, audits, consultations)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from consultations.models import Consultation, DoctorAvailabilitySlot
from profiles.models import DoctorProfile
from profiles.services import approve_doctor_profile

User = get_user_model()


class AdminDashboardAPITests(APITestCase):
    """Verify ADMIN-only access, pagination/filtering, and zero secret exposure."""

    def setUp(self):
        self.patient = User.objects.create_user(
            username="adm_p1",
            email="adm_p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doc_user = User.objects.create_user(
            username="adm_d1",
            email="adm_d1@example.com",
            password="StrongPassword123!",
            first_name="Vikram",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=False,
        )
        self.doc_profile = DoctorProfile.objects.create(
            user=self.doc_user,
            full_name="Dr. Vikram Mehta",
            phone_number="+919811122233",
            specialization="General Medicine",
            qualification="MBBS",
            medical_registration_number="REG-ADM-01",
            registration_council="MMC",
            years_of_experience=6,
            verification_status=DoctorProfile.VerificationStatus.PENDING,
        )
        self.admin = User.objects.create_user(
            username="adm_admin",
            email="adm_admin@example.com",
            password="StrongPassword123!",
            first_name="Admin",
            last_name="User",
            role=User.Role.ADMIN,
            is_staff=True,
            is_verified=True,
        )

        self.overview_url = reverse("admin-overview")
        self.doctors_url = reverse("admin-doctors-all")
        self.patients_url = reverse("admin-patients-list")
        self.audits_url = reverse("admin-audits-list")
        self.consultations_url = reverse("admin-consultation-list")

    def test_non_admin_and_unauthenticated_blocked(self):
        for url in (
            self.overview_url,
            self.doctors_url,
            self.patients_url,
            self.audits_url,
            self.consultations_url,
        ):
            self.client.force_authenticate(user=None)
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

            self.client.force_authenticate(user=self.patient)
            self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

            self.client.force_authenticate(user=self.doc_user)
            self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_overview_lists_and_audits(self):
        approve_doctor_profile(self.doc_profile.id, self.admin, notes="Looks good")
        slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.doc_profile,
            start_time=timezone.now() + timedelta(hours=4),
            end_time=timezone.now() + timedelta(hours=5),
            status=DoctorAvailabilitySlot.SlotStatus.HELD,
        )
        Consultation.objects.create(
            patient=self.patient,
            doctor=self.doc_profile,
            slot=slot,
            status=Consultation.ConsultationStatus.PENDING,
        )

        self.client.force_authenticate(user=self.admin)

        ov = self.client.get(self.overview_url)
        self.assertEqual(ov.status_code, status.HTTP_200_OK)
        self.assertEqual(ov.data["total_patients"], 1)
        self.assertEqual(ov.data["approved_doctors"], 1)
        self.assertEqual(ov.data["pending_consultations"], 1)

        docs = self.client.get(self.doctors_url, {"status": "APPROVED"})
        self.assertEqual(docs.status_code, status.HTTP_200_OK)
        self.assertEqual(docs.data["count"], 1)

        pts = self.client.get(self.patients_url, {"search": "adm_p1"})
        self.assertEqual(pts.status_code, status.HTTP_200_OK)
        self.assertEqual(pts.data["count"], 1)
        self.assertNotIn("password", pts.data["results"][0])

        auds = self.client.get(self.audits_url)
        self.assertEqual(auds.status_code, status.HTTP_200_OK)
        self.assertEqual(auds.data["count"], 1)
        self.assertEqual(auds.data["results"][0]["new_status"], "APPROVED")

        cons = self.client.get(self.consultations_url, {"status": "PENDING"})
        self.assertEqual(cons.status_code, status.HTTP_200_OK)
        self.assertEqual(cons.data["count"], 1)
        self.assertNotIn("reason", cons.data["results"][0])
        self.assertNotIn("doctor_response_note", cons.data["results"][0])
