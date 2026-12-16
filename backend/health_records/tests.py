"""Tests for Phase 5: Patient Health Records, private attachments, filtering, and IDOR protection."""

import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from health_records.models import HealthRecord, HealthRecordAttachment

User = get_user_model()

VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"


class HealthRecordTests(APITestCase):
    """Verify CRUD, ownership isolation, file validation, search/filtering, and cleanup."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._temp_storage = tempfile.mkdtemp(prefix="test_health_records_")
        cls._override = override_settings(PRIVATE_STORAGE_ROOT=cls._temp_storage)
        cls._override.enable()
        HealthRecordAttachment._meta.get_field("file").storage.location = cls._temp_storage

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        shutil.rmtree(cls._temp_storage, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.patient1 = User.objects.create_user(
            username="hr_p1",
            email="hr_p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.patient2 = User.objects.create_user(
            username="hr_p2",
            email="hr_p2@example.com",
            password="StrongPassword123!",
            first_name="Ravi",
            last_name="Kumar",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doctor = User.objects.create_user(
            username="hr_doc",
            email="hr_doc@example.com",
            password="StrongPassword123!",
            first_name="Dr",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        self.admin = User.objects.create_user(
            username="hr_admin",
            email="hr_admin@example.com",
            password="StrongPassword123!",
            first_name="Admin",
            last_name="User",
            role=User.Role.ADMIN,
            is_staff=True,
            is_verified=True,
        )

        self.list_create_url = reverse("health-record-list-create")

    def _record_payload(self, **overrides):
        data = {
            "title": "CBC Blood Test",
            "record_type": "LAB_REPORT",
            "record_date": "2026-11-10",
            "healthcare_provider": "City Diagnostics",
            "description": "Routine complete blood count.",
        }
        data.update(overrides)
        return data

    def test_unauthenticated_and_non_patient_denied(self):
        self.assertEqual(
            self.client.get(self.list_create_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        for user in (self.doctor, self.admin):
            self.client.force_authenticate(user=user)
            self.assertEqual(
                self.client.get(self.list_create_url).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                self.client.post(self.list_create_url, self._record_payload(), format="json").status_code,
                status.HTTP_403_FORBIDDEN,
            )

    def test_patient_crud_and_ownership_rejection(self):
        self.client.force_authenticate(user=self.patient1)

        # Cannot assign another patient in body
        bad = self._record_payload(patient=self.patient2.id)
        self.assertEqual(
            self.client.post(self.list_create_url, bad, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Create
        res = self.client.post(self.list_create_url, self._record_payload(), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        record_id = res.data["id"]

        # Retrieve list & detail
        self.assertEqual(len(self.client.get(self.list_create_url).data), 1)
        detail_url = reverse("health-record-detail", args=[record_id])
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_200_OK)

        # Update
        patch_res = self.client.patch(detail_url, {"title": "Updated CBC Report"}, format="json")
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data["title"], "Updated CBC Report")

        # Patient 2 cannot retrieve, update, or delete Patient 1's record
        self.client.force_authenticate(user=self.patient2)
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.patch(detail_url, {"title": "Hack"}, format="json").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_404_NOT_FOUND)

        # Patient 1 deletes own record
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(HealthRecord.objects.filter(id=record_id).exists())

    def test_attachments_validation_idor_and_file_cleanup(self):
        self.client.force_authenticate(user=self.patient1)
        rec = self.client.post(self.list_create_url, self._record_payload(), format="json").data
        upload_url = reverse("health-record-attachment-upload", args=[rec["id"]])

        # Unsupported extension (.exe) rejected
        exe_file = SimpleUploadedFile("malware.exe", b"MZ\x90\x00", content_type="application/octet-stream")
        self.assertEqual(
            self.client.post(upload_url, {"file": exe_file}, format="multipart").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Invalid signature (.pdf containing plain text) rejected
        fake_pdf = SimpleUploadedFile("fake.pdf", b"plain text", content_type="application/pdf")
        self.assertEqual(
            self.client.post(upload_url, {"file": fake_pdf}, format="multipart").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Oversized (> 10 MB) rejected
        big_pdf = SimpleUploadedFile(
            "huge.pdf",
            VALID_PDF_BYTES + b"0" * (10 * 1024 * 1024 + 5),
            content_type="application/pdf",
        )
        self.assertEqual(
            self.client.post(upload_url, {"file": big_pdf}, format="multipart").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Valid PDF & PNG succeed without exposing file path
        valid_pdf = SimpleUploadedFile("../../etc/report.pdf", VALID_PDF_BYTES, content_type="application/pdf")
        att_res = self.client.post(upload_url, {"file": valid_pdf}, format="multipart")
        self.assertEqual(att_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(att_res.data["original_filename"], "report.pdf")
        self.assertNotIn("file", att_res.data)
        att_id = att_res.data["id"]

        valid_png = SimpleUploadedFile("scan.png", VALID_PNG_BYTES, content_type="image/png")
        self.assertEqual(
            self.client.post(upload_url, {"file": valid_png}, format="multipart").status_code,
            status.HTTP_201_CREATED,
        )

        att_obj = HealthRecordAttachment.objects.get(id=att_id)
        stored_path = att_obj.file.path
        self.assertTrue(os.path.exists(stored_path))

        # Patient 2 cannot download or delete Patient 1's attachment
        download_url = reverse("health-record-attachment-download", args=[att_id])
        delete_att_url = reverse("health-record-attachment-delete", args=[att_id])
        self.client.force_authenticate(user=self.patient2)
        self.assertEqual(self.client.get(download_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete(delete_att_url).status_code, status.HTTP_404_NOT_FOUND)

        # Patient 1 can download and delete attachment (cleans up stored file)
        self.client.force_authenticate(user=self.patient1)
        dl = self.client.get(download_url)
        self.assertEqual(dl.status_code, status.HTTP_200_OK)
        for closer in getattr(dl, "_resource_closers", []):
            closer()

        self.assertEqual(self.client.delete(delete_att_url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(os.path.exists(stored_path))

    def test_search_and_filtering(self):
        self.client.force_authenticate(user=self.patient1)
        self.client.post(
            self.list_create_url,
            self._record_payload(
                title="Dengue NS1 Lab",
                record_type="LAB_REPORT",
                record_date="2026-10-01",
                healthcare_provider="Apollo Clinic",
            ),
            format="json",
        )
        self.client.post(
            self.list_create_url,
            self._record_payload(
                title="Tetanus Booster",
                record_type="VACCINATION",
                record_date="2026-11-15",
                healthcare_provider="Metro Hospital",
            ),
            format="json",
        )

        # Filter by record_type
        res = self.client.get(self.list_create_url, {"record_type": "VACCINATION"})
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["title"], "Tetanus Booster")

        # Filter by date range
        res = self.client.get(
            self.list_create_url,
            {"date_from": "2026-11-01", "date_to": "2026-11-20"},
        )
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["title"], "Tetanus Booster")

        # Search by provider
        res = self.client.get(self.list_create_url, {"search": "Apollo"})
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["title"], "Dengue NS1 Lab")

        # Invalid filter rejected
        self.assertEqual(
            self.client.get(self.list_create_url, {"record_type": "INVALID"}).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
