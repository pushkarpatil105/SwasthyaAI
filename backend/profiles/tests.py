"""Tests for Phase 2: Patient/Doctor profiles, private documents, and verification workflow."""

import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from profiles.models import DoctorProfile, DoctorVerificationAudit, DoctorVerificationDocument, PatientProfile

User = get_user_model()

VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"


class ProfileAndVerificationTests(APITestCase):
    """End-to-end tests for profile CRUD, document security, and admin verification."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._temp_storage = tempfile.mkdtemp(prefix="test_private_docs_")
        cls._override = override_settings(PRIVATE_STORAGE_ROOT=cls._temp_storage)
        cls._override.enable()
        # Ensure FileField storage uses the temporary test directory
        DoctorVerificationDocument._meta.get_field("file").storage.location = cls._temp_storage

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        shutil.rmtree(cls._temp_storage, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.patient1 = User.objects.create_user(
            username="patient1",
            email="patient1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.patient2 = User.objects.create_user(
            username="patient2",
            email="patient2@example.com",
            password="StrongPassword123!",
            first_name="Ravi",
            last_name="Kumar",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doctor1 = User.objects.create_user(
            username="doctor1",
            email="doctor1@example.com",
            password="StrongPassword123!",
            first_name="Vikram",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=False,
        )
        self.doctor2 = User.objects.create_user(
            username="doctor2",
            email="doctor2@example.com",
            password="StrongPassword123!",
            first_name="Neha",
            last_name="Singh",
            role=User.Role.DOCTOR,
            is_verified=False,
        )
        self.admin = User.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password="StrongPassword123!",
            first_name="Site",
            last_name="Admin",
            role=User.Role.ADMIN,
            is_staff=True,
            is_verified=True,
        )

        self.patient_url = reverse("patient-profile")
        self.doctor_url = reverse("doctor-profile")
        self.docs_url = reverse("doctor-documents")
        self.pending_url = reverse("admin-doctors-pending")
        self.reviewed_url = reverse("admin-doctors-reviewed")

    def _patient_data(self, **overrides):
        data = {
            "full_name": "Asha Rao",
            "date_of_birth": "1995-05-15",
            "gender": "FEMALE",
            "phone_number": "+919876543210",
            "address": "12 MG Road, Pune",
            "emergency_contact_name": "Suresh Rao",
            "emergency_contact_phone": "+919876543211",
        }
        data.update(overrides)
        return data

    def _doctor_data(self, reg_no="MED-2026-001", **overrides):
        data = {
            "full_name": "Dr. Vikram Mehta",
            "gender": "MALE",
            "phone_number": "+919811122233",
            "specialization": "General Medicine",
            "qualification": "MBBS, MD",
            "medical_registration_number": reg_no,
            "registration_council": "Maharashtra Medical Council",
            "years_of_experience": 6,
            "professional_bio": "Internal medicine and infectious disease care.",
        }
        data.update(overrides)
        return data

    def test_admin_notified_only_when_a_doctor_enters_review(self):
        self.client.force_authenticate(self.doctor1)
        response = self.client.patch(self.doctor_url, self._doctor_data(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.admin.notifications.get().notification_type, "DOCTOR_REVIEW_REQUESTED")
        self.assertFalse(self.patient1.notifications.exists())
        response = self.client.patch(self.doctor_url, {"professional_bio": "Updated"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.admin.notifications.count(), 1)

    def test_patient_profile_create_update_and_isolation(self):
        self.client.force_authenticate(user=self.patient1)

        # Initially null
        res = self.client.get(self.patient_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIsNone(res.data["profile"])

        # Create profile
        res = self.client.patch(self.patient_url, self._patient_data(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["profile"]["full_name"], "Asha Rao")

        # Patient 2 sees only their own (null) profile, never Patient 1's
        self.client.force_authenticate(user=self.patient2)
        res2 = self.client.get(self.patient_url)
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertIsNone(res2.data["profile"])

    def test_patient_validation_and_privileged_field_rejection(self):
        self.client.force_authenticate(user=self.patient1)

        future_dob = (date.today() + timedelta(days=5)).isoformat()
        res = self.client.patch(self.patient_url, self._patient_data(date_of_birth=future_dob), format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.patch(self.patient_url, self._patient_data(phone_number="abc"), format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        res = self.client.patch(self.patient_url, self._patient_data(role="ADMIN"), format="json")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_doctor_cannot_self_approve_or_escalate_privileges(self):
        self.client.force_authenticate(user=self.doctor1)

        # Cannot inject verification_status or is_verified
        res = self.client.patch(
            self.doctor_url,
            self._doctor_data(verification_status="APPROVED"),
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid creation starts as PENDING
        res = self.client.patch(self.doctor_url, self._doctor_data(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["profile"]["verification_status"], DoctorProfile.VerificationStatus.PENDING)
        doctor_id = res.data["profile"]["id"]

        # Doctor cannot call admin approve endpoint
        approve_url = reverse("admin-doctor-approve", args=[doctor_id])
        self.assertEqual(self.client.post(approve_url).status_code, status.HTTP_403_FORBIDDEN)

        # Patient cannot access doctor verification endpoints
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(self.client.get(self.pending_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.post(approve_url).status_code, status.HTTP_403_FORBIDDEN)

    def test_document_upload_validation_and_private_access(self):
        self.client.force_authenticate(user=self.doctor1)
        self.client.patch(self.doctor_url, self._doctor_data(), format="json")

        # Spoofed PDF (plain text with .pdf extension) must be rejected
        fake_pdf = SimpleUploadedFile("fake.pdf", b"not a real pdf", content_type="application/pdf")
        res = self.client.post(
            self.docs_url,
            {"document_type": "MEDICAL_LICENSE", "file": fake_pdf},
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Oversized (>5 MB) must be rejected
        big_pdf = SimpleUploadedFile(
            "big.pdf",
            VALID_PDF_BYTES + b"0" * (5 * 1024 * 1024 + 10),
            content_type="application/pdf",
        )
        res = self.client.post(
            self.docs_url,
            {"document_type": "MEDICAL_LICENSE", "file": big_pdf},
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid PNG succeeds and never exposes public URL
        valid_png = SimpleUploadedFile("license.png", VALID_PNG_BYTES, content_type="image/png")
        res = self.client.post(
            self.docs_url,
            {"document_type": "MEDICAL_LICENSE", "file": valid_png},
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("file", res.data)
        doc_id = res.data["id"]

        # Public user cannot download document
        download_url = reverse("doctor-document-download", args=[doc_id])
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(download_url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Another doctor cannot download or delete doctor1's document
        self.client.force_authenticate(user=self.doctor2)
        self.assertEqual(self.client.get(download_url).status_code, status.HTTP_404_NOT_FOUND)
        delete_url = reverse("doctor-document-delete", args=[doc_id])
        self.assertEqual(self.client.delete(delete_url).status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_verification_approve_reject_resubmit_and_reverify(self):
        # Doctor creates profile and uploads document
        self.client.force_authenticate(user=self.doctor1)
        prof_res = self.client.patch(self.doctor_url, self._doctor_data(), format="json")
        doctor_id = prof_res.data["profile"]["id"]
        valid_pdf = SimpleUploadedFile("degree.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        doc_res = self.client.post(
            self.docs_url,
            {"document_type": "DEGREE_CERTIFICATE", "file": valid_pdf},
            format="multipart",
        )
        doc_id = doc_res.data["id"]

        # Admin lists pending, rejects without reason -> 400, then rejects with reason -> 200
        self.client.force_authenticate(user=self.admin)
        pending_res = self.client.get(self.pending_url)
        self.assertEqual(pending_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(pending_res.data), 1)

        reject_url = reverse("admin-doctor-reject", args=[doctor_id])
        self.assertEqual(self.client.post(reject_url, {"reason": ""}, format="json").status_code, status.HTTP_400_BAD_REQUEST)

        rej_res = self.client.post(
            reject_url,
            {"reason": "Registration number image was blurry."},
            format="json",
        )
        self.assertEqual(rej_res.status_code, status.HTTP_200_OK)
        self.assertEqual(rej_res.data["verification_status"], DoctorProfile.VerificationStatus.REJECTED)
        self.doctor1.refresh_from_db()
        self.assertFalse(self.doctor1.is_verified)

        # Document used in completed decision cannot be deleted
        self.client.force_authenticate(user=self.doctor1)
        delete_url = reverse("doctor-document-delete", args=[doc_id])
        self.assertEqual(self.client.delete(delete_url).status_code, status.HTTP_400_BAD_REQUEST)

        # Doctor resubmits corrected profile -> returns to PENDING and clears rejection_reason
        resub = self.client.patch(
            self.doctor_url,
            {"professional_bio": "Updated bio and uploaded clearer certificate."},
            format="json",
        )
        self.assertEqual(resub.status_code, status.HTTP_200_OK)
        self.assertEqual(resub.data["profile"]["verification_status"], DoctorProfile.VerificationStatus.PENDING)
        self.assertEqual(resub.data["profile"]["rejection_reason"], "")

        # Admin approves -> APPROVED and user.is_verified=True
        self.client.force_authenticate(user=self.admin)
        approve_url = reverse("admin-doctor-approve", args=[doctor_id])
        app_res = self.client.post(approve_url, {"notes": "Verified against council registry."}, format="json")
        self.assertEqual(app_res.status_code, status.HTTP_200_OK)
        self.assertEqual(app_res.data["verification_status"], DoctorProfile.VerificationStatus.APPROVED)
        self.doctor1.refresh_from_db()
        self.assertTrue(self.doctor1.is_verified)

        # Reviewed list shows approved doctor
        reviewed_res = self.client.get(self.reviewed_url)
        self.assertEqual(len(reviewed_res.data), 1)

        # Approved doctor changing credential field triggers PENDING re-review and revokes is_verified
        self.client.force_authenticate(user=self.doctor1)
        reedit = self.client.patch(
            self.doctor_url,
            {"specialization": "Cardiology"},
            format="json",
        )
        self.assertEqual(reedit.status_code, status.HTTP_200_OK)
        self.assertEqual(reedit.data["profile"]["verification_status"], DoctorProfile.VerificationStatus.PENDING)
        self.doctor1.refresh_from_db()
        self.assertFalse(self.doctor1.is_verified)

        # Audit history preserved (REJECTED, RESUBMIT->PENDING, APPROVED, CREDENTIAL_EDIT->PENDING)
        self.assertEqual(DoctorVerificationAudit.objects.filter(doctor_profile_id=doctor_id).count(), 4)

    def test_cross_role_and_doctor_profile_isolation(self):
        self.client.force_authenticate(user=self.doctor1)
        self.client.patch(self.doctor_url, self._doctor_data(), format="json")

        # Doctor cannot access patient-only endpoint
        self.assertEqual(self.client.get(self.patient_url).status_code, status.HTTP_403_FORBIDDEN)

        # Doctor 2 sees only their own (null) profile, never Doctor 1's
        self.client.force_authenticate(user=self.doctor2)
        res2 = self.client.get(self.doctor_url)
        self.assertEqual(res2.status_code, status.HTTP_200_OK)
        self.assertIsNone(res2.data["profile"])

        # Patient cannot access doctor-only profile or document endpoints
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(self.client.get(self.doctor_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(self.docs_url).status_code, status.HTTP_403_FORBIDDEN)
