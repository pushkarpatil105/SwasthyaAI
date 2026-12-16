"""Models for patient-owned health records and private medical attachments."""

import uuid
from pathlib import Path

from django.conf import settings
from django.db import models

from profiles.storage import private_document_storage


def health_record_upload_path(instance, filename: str) -> str:
    """Store attachments under an unguessable UUID path per patient."""
    ext = Path(filename).suffix.lower()
    if ext not in {".pdf", ".jpg", ".jpeg", ".png"}:
        ext = ".bin"
    return (
        f"health_records/patient_{instance.health_record.patient_id}/"
        f"{uuid.uuid4().hex}{ext}"
    )


class HealthRecord(models.Model):
    """Patient-maintained health record (separate from ML screening assessments)."""

    class RecordType(models.TextChoices):
        LAB_REPORT = "LAB_REPORT", "Lab Report"
        PRESCRIPTION = "PRESCRIPTION", "Prescription"
        DIAGNOSIS = "DIAGNOSIS", "Diagnosis"
        VACCINATION = "VACCINATION", "Vaccination"
        DISCHARGE_SUMMARY = "DISCHARGE_SUMMARY", "Discharge Summary"
        MEDICAL_CERTIFICATE = "MEDICAL_CERTIFICATE", "Medical Certificate"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="health_records",
    )
    title = models.CharField(max_length=200)
    record_type = models.CharField(max_length=30, choices=RecordType.choices)
    record_date = models.DateField()
    healthcare_provider = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"HealthRecord({self.title}, patient={self.patient_id})"


class HealthRecordAttachment(models.Model):
    """Private medical document attached to a patient's HealthRecord."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    health_record = models.ForeignKey(
        HealthRecord,
        on_delete=models.CASCADE,
        related_name="attachments",
    )
    file = models.FileField(
        storage=private_document_storage,
        upload_to=health_record_upload_path,
    )
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    file_size = models.PositiveIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-uploaded_at",)

    def __str__(self) -> str:
        return f"Attachment({self.original_filename}, record={self.health_record_id})"
