"""Patient profile, Doctor profile, verification documents, and audit models."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from accounts.models import User
from .storage import doctor_document_upload_path, private_document_storage
from .validators import validate_date_of_birth, validate_phone_number


class GenderChoices(models.TextChoices):
    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"
    OTHER = "OTHER", "Other"
    PREFER_NOT_TO_SAY = "PREFER_NOT_TO_SAY", "Prefer not to say"


class PatientProfile(models.Model):
    """Demographic and contact details for a PATIENT account (no medical records)."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patient_profile",
    )
    full_name = models.CharField(max_length=150)
    date_of_birth = models.DateField(validators=[validate_date_of_birth])
    gender = models.CharField(max_length=24, choices=GenderChoices.choices)
    phone_number = models.CharField(max_length=20, validators=[validate_phone_number])
    address = models.TextField()
    emergency_contact_name = models.CharField(max_length=150)
    emergency_contact_phone = models.CharField(max_length=20, validators=[validate_phone_number])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self) -> None:
        if self.user_id and self.user.role != User.Role.PATIENT:
            raise ValidationError("PatientProfile can only belong to a PATIENT user.")

    def __str__(self) -> str:
        return f"PatientProfile({self.full_name})"


class DoctorProfile(models.Model):
    """Professional credentials and administrator verification state for a DOCTOR account."""

    class VerificationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    CREDENTIAL_FIELDS = (
        "specialization",
        "qualification",
        "medical_registration_number",
        "registration_council",
    )

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doctor_profile",
    )
    full_name = models.CharField(max_length=150)
    gender = models.CharField(max_length=24, choices=GenderChoices.choices, blank=True)
    phone_number = models.CharField(max_length=20, validators=[validate_phone_number])
    specialization = models.CharField(max_length=120)
    qualification = models.CharField(max_length=200)
    medical_registration_number = models.CharField(max_length=80, unique=True)
    registration_council = models.CharField(max_length=150)
    years_of_experience = models.PositiveSmallIntegerField()
    professional_bio = models.TextField(blank=True)

    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )
    rejection_reason = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_doctor_profiles",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self) -> None:
        if self.user_id and self.user.role != User.Role.DOCTOR:
            raise ValidationError("DoctorProfile can only belong to a DOCTOR user.")

    def __str__(self) -> str:
        return f"DoctorProfile({self.full_name} - {self.verification_status})"


class DoctorVerificationDocument(models.Model):
    """Private credential document submitted by a doctor for admin review."""

    class DocumentType(models.TextChoices):
        MEDICAL_LICENSE = "MEDICAL_LICENSE", "Medical Registration / License"
        DEGREE_CERTIFICATE = "DEGREE_CERTIFICATE", "Medical Degree Certificate"
        GOVERNMENT_ID = "GOVERNMENT_ID", "Government Photo ID"
        OTHER = "OTHER", "Other Supporting Document"

    class DocumentStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    doctor_profile = models.ForeignKey(
        DoctorProfile,
        on_delete=models.CASCADE,
        related_name="documents",
    )
    document_type = models.CharField(max_length=30, choices=DocumentType.choices)
    file = models.FileField(
        storage=private_document_storage,
        upload_to=doctor_document_upload_path,
    )
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=100)
    file_size = models.PositiveIntegerField()
    verification_status = models.CharField(
        max_length=20,
        choices=DocumentStatus.choices,
        default=DocumentStatus.PENDING,
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Doc({self.doctor_profile_id}, {self.document_type}, {self.verification_status})"


class DoctorVerificationAudit(models.Model):
    """Immutable audit trail for every doctor verification status transition."""

    doctor_profile = models.ForeignKey(
        DoctorProfile,
        on_delete=models.CASCADE,
        related_name="verification_audits",
    )
    previous_status = models.CharField(
        max_length=20,
        choices=DoctorProfile.VerificationStatus.choices,
    )
    new_status = models.CharField(
        max_length=20,
        choices=DoctorProfile.VerificationStatus.choices,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verification_actions",
    )
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Audit({self.doctor_profile_id}: {self.previous_status} -> {self.new_status})"
