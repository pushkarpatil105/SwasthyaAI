"""Serializers for patient health records and private attachments."""

from datetime import date

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import HealthRecord, HealthRecordAttachment
from .validators import inspect_attachment_file


class HealthRecordAttachmentSerializer(serializers.ModelSerializer):
    """Metadata-only serializer for attachments (never exposes raw file path/URL)."""

    file = serializers.FileField(write_only=True, required=True)

    class Meta:
        model = HealthRecordAttachment
        fields = (
            "id",
            "file",
            "original_filename",
            "content_type",
            "file_size",
            "uploaded_at",
        )
        read_only_fields = (
            "id",
            "original_filename",
            "content_type",
            "file_size",
            "uploaded_at",
        )

    def validate_file(self, value):
        try:
            content_type, clean_name = inspect_attachment_file(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc
        self._detected_content_type = content_type
        self._clean_filename = clean_name
        return value

    def create(self, validated_data: dict) -> HealthRecordAttachment:
        uploaded = validated_data["file"]
        return HealthRecordAttachment.objects.create(
            health_record=self.context["health_record"],
            file=uploaded,
            original_filename=getattr(self, "_clean_filename", "attachment"),
            content_type=getattr(self, "_detected_content_type", "application/octet-stream"),
            file_size=uploaded.size,
        )


class HealthRecordSerializer(serializers.ModelSerializer):
    """Create, list, retrieve, or update a patient's own health record."""

    attachments = HealthRecordAttachmentSerializer(many=True, read_only=True)

    class Meta:
        model = HealthRecord
        fields = (
            "id",
            "title",
            "record_type",
            "record_date",
            "healthcare_provider",
            "description",
            "attachments",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "attachments", "created_at", "updated_at")

    def validate_record_date(self, value: date) -> date:
        if value > date.today():
            raise serializers.ValidationError("Record date cannot be in the future.")
        return value

    def validate(self, attrs: dict) -> dict:
        if isinstance(self.initial_data, dict) and "patient" in self.initial_data:
            raise serializers.ValidationError(
                {"patient": "Ownership cannot be assigned or modified via request body."}
            )
        return attrs
