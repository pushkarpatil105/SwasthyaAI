"""Serializers for patient profiles, doctor profiles, documents, and admin review."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import (
    DoctorProfile,
    DoctorVerificationAudit,
    DoctorVerificationDocument,
    PatientProfile,
)
from .validators import inspect_uploaded_document

PRIVILEGED_REJECTED_KEYS = {"role", "is_staff", "is_superuser", "is_verified", "verification_status"}


def _reject_privileged_keys(initial_data) -> None:
    if isinstance(initial_data, dict):
        forbidden = PRIVILEGED_REJECTED_KEYS.intersection(initial_data.keys())
        if forbidden:
            raise serializers.ValidationError(
                {k: "This field cannot be modified through profile endpoints." for k in sorted(forbidden)}
            )


class PatientProfileSerializer(serializers.ModelSerializer):
    """Create or update the authenticated patient's own profile."""

    class Meta:
        model = PatientProfile
        fields = (
            "id",
            "full_name",
            "date_of_birth",
            "gender",
            "phone_number",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs: dict) -> dict:
        _reject_privileged_keys(self.initial_data)
        return attrs


class DoctorVerificationDocumentSerializer(serializers.ModelSerializer):
    """Metadata-only serializer for verification documents (never exposes raw file path/URL)."""

    file = serializers.FileField(write_only=True, required=True)

    class Meta:
        model = DoctorVerificationDocument
        fields = (
            "id",
            "document_type",
            "file",
            "original_filename",
            "content_type",
            "file_size",
            "verification_status",
            "uploaded_at",
        )
        read_only_fields = (
            "id",
            "original_filename",
            "content_type",
            "file_size",
            "verification_status",
            "uploaded_at",
        )

    def validate_file(self, value):
        try:
            content_type, original_name = inspect_uploaded_document(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc
        self._detected_content_type = content_type
        self._original_filename = original_name
        return value

    def create(self, validated_data: dict) -> DoctorVerificationDocument:
        uploaded = validated_data["file"]
        return DoctorVerificationDocument.objects.create(
            doctor_profile=self.context["doctor_profile"],
            document_type=validated_data["document_type"],
            file=uploaded,
            original_filename=getattr(self, "_original_filename", uploaded.name),
            content_type=getattr(self, "_detected_content_type", "application/octet-stream"),
            file_size=uploaded.size,
        )


class DoctorVerificationAuditSerializer(serializers.ModelSerializer):
    """Read-only audit entry for verification history."""

    reviewed_by_email = serializers.EmailField(source="reviewed_by.email", read_only=True)

    class Meta:
        model = DoctorVerificationAudit
        fields = (
            "id",
            "previous_status",
            "new_status",
            "reviewed_by_email",
            "reason",
            "created_at",
        )
        read_only_fields = fields


class DoctorProfileSerializer(serializers.ModelSerializer):
    """Create or update the authenticated doctor's own profile with re-review rules."""

    reviewed_by_email = serializers.EmailField(source="reviewed_by.email", read_only=True)

    class Meta:
        model = DoctorProfile
        fields = (
            "id",
            "full_name",
            "gender",
            "phone_number",
            "specialization",
            "qualification",
            "medical_registration_number",
            "registration_council",
            "years_of_experience",
            "professional_bio",
            "verification_status",
            "rejection_reason",
            "reviewed_at",
            "reviewed_by_email",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "verification_status",
            "rejection_reason",
            "reviewed_at",
            "reviewed_by_email",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs: dict) -> dict:
        _reject_privileged_keys(self.initial_data)
        return attrs

    def update(self, instance: DoctorProfile, validated_data: dict) -> DoctorProfile:
        with transaction.atomic():
            previous_status = instance.verification_status
            credentials_changed = any(
                field in validated_data and validated_data[field] != getattr(instance, field)
                for field in DoctorProfile.CREDENTIAL_FIELDS
            )

            for attr, val in validated_data.items():
                setattr(instance, attr, val)

            if previous_status == DoctorProfile.VerificationStatus.APPROVED and credentials_changed:
                instance.verification_status = DoctorProfile.VerificationStatus.PENDING
                instance.rejection_reason = ""
                instance.user.is_verified = False
                instance.user.save(update_fields=["is_verified"])
                DoctorVerificationAudit.objects.create(
                    doctor_profile=instance,
                    previous_status=previous_status,
                    new_status=DoctorProfile.VerificationStatus.PENDING,
                    reviewed_by=instance.user,
                    reason="Approved doctor updated credential fields; returned to PENDING review.",
                )
            elif previous_status == DoctorProfile.VerificationStatus.REJECTED:
                instance.verification_status = DoctorProfile.VerificationStatus.PENDING
                instance.rejection_reason = ""
                instance.user.is_verified = False
                instance.user.save(update_fields=["is_verified"])
                DoctorVerificationAudit.objects.create(
                    doctor_profile=instance,
                    previous_status=previous_status,
                    new_status=DoctorProfile.VerificationStatus.PENDING,
                    reviewed_by=instance.user,
                    reason="Doctor resubmitted corrected profile after rejection.",
                )

            instance.save()
            return instance


class AdminDoctorListSerializer(serializers.ModelSerializer):
    """Summary serializer for admin pending/reviewed doctor lists."""

    email = serializers.EmailField(source="user.email", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    document_count = serializers.IntegerField(source="documents.count", read_only=True)

    class Meta:
        model = DoctorProfile
        fields = (
            "id",
            "full_name",
            "email",
            "username",
            "specialization",
            "qualification",
            "medical_registration_number",
            "registration_council",
            "years_of_experience",
            "verification_status",
            "rejection_reason",
            "reviewed_at",
            "document_count",
            "created_at",
        )


class AdminDoctorDetailSerializer(AdminDoctorListSerializer):
    """Detailed doctor view for admin review, including documents metadata and audit history."""

    documents = DoctorVerificationDocumentSerializer(many=True, read_only=True)
    verification_audits = DoctorVerificationAuditSerializer(many=True, read_only=True)

    class Meta(AdminDoctorListSerializer.Meta):
        fields = AdminDoctorListSerializer.Meta.fields + (
            "gender",
            "phone_number",
            "professional_bio",
            "documents",
            "verification_audits",
        )


class AdminDecisionReasonSerializer(serializers.Serializer):
    """Mandatory reason for rejection; optional notes for approval."""

    reason = serializers.CharField(required=True, allow_blank=False, trim_whitespace=True)


class AdminPatientSummarySerializer(serializers.Serializer):
    """Safe patient summary for admins (no passwords, tokens, or medical records)."""

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    date_joined = serializers.DateTimeField(read_only=True)
    has_profile = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()
    phone_number = serializers.SerializerMethodField()

    def get_has_profile(self, obj) -> bool:
        return hasattr(obj, "patient_profile") and obj.patient_profile is not None

    def get_full_name(self, obj) -> str:
        if hasattr(obj, "patient_profile") and obj.patient_profile:
            return obj.patient_profile.full_name
        return f"{obj.first_name} {obj.last_name}".strip() or obj.username

    def get_phone_number(self, obj) -> str:
        if hasattr(obj, "patient_profile") and obj.patient_profile:
            return obj.patient_profile.phone_number
        return ""


class AdminAuditLogSerializer(serializers.ModelSerializer):
    """Audit log entry with doctor and reviewing admin identifiers."""

    doctor_profile_id = serializers.IntegerField(source="doctor_profile.id", read_only=True)
    doctor_name = serializers.CharField(source="doctor_profile.full_name", read_only=True)
    doctor_email = serializers.EmailField(source="doctor_profile.user.email", read_only=True)
    reviewed_by_email = serializers.EmailField(source="reviewed_by.email", read_only=True)

    class Meta:
        model = DoctorVerificationAudit
        fields = (
            "id",
            "doctor_profile_id",
            "doctor_name",
            "doctor_email",
            "previous_status",
            "new_status",
            "reviewed_by_email",
            "reason",
            "created_at",
        )
        read_only_fields = fields
