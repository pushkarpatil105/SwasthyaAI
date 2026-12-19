"""Serializers for doctor availability, doctor discovery, and consultations."""

from django.utils import timezone
from rest_framework import serializers

from profiles.models import DoctorProfile

from .models import CallSession, Consultation, DoctorAvailabilitySlot


class DoctorAvailabilitySlotSerializer(serializers.ModelSerializer):
    """Create, list, or update date-specific availability slots for an approved doctor."""

    class Meta:
        model = DoctorAvailabilitySlot
        fields = (
            "id",
            "start_time",
            "end_time",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs: dict) -> dict:
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))

        if start is None or end is None:
            raise serializers.ValidationError("Both start_time and end_time are required.")
        if end <= start:
            raise serializers.ValidationError({"end_time": "end_time must be after start_time."})
        if start <= timezone.now():
            raise serializers.ValidationError({"start_time": "Slot start_time must be in the future."})

        if self.instance is not None:
            if self.instance.status != DoctorAvailabilitySlot.SlotStatus.OPEN:
                raise serializers.ValidationError("Only OPEN slots can be modified.")
            new_status = attrs.get("status", self.instance.status)
            if new_status not in {
                DoctorAvailabilitySlot.SlotStatus.OPEN,
                DoctorAvailabilitySlot.SlotStatus.CANCELLED,
            }:
                raise serializers.ValidationError(
                    {"status": "Doctors can only keep a slot OPEN or mark it CANCELLED."}
                )
        else:
            if "status" in attrs and attrs["status"] != DoctorAvailabilitySlot.SlotStatus.OPEN:
                raise serializers.ValidationError({"status": "New slots must start as OPEN."})

        doctor = self.context["doctor_profile"]
        overlapping = DoctorAvailabilitySlot.objects.filter(
            doctor=doctor,
            is_deleted=False,
            status__in=[
                DoctorAvailabilitySlot.SlotStatus.OPEN,
                DoctorAvailabilitySlot.SlotStatus.HELD,
                DoctorAvailabilitySlot.SlotStatus.BOOKED,
            ],
            start_time__lt=end,
            end_time__gt=start,
        )
        if self.instance is not None:
            overlapping = overlapping.exclude(id=self.instance.id)
        if overlapping.exists():
            raise serializers.ValidationError("This time slot overlaps with an existing active slot.")

        return attrs


class PublicSlotSerializer(serializers.ModelSerializer):
    """Minimal upcoming OPEN slot info exposed to patients."""

    class Meta:
        model = DoctorAvailabilitySlot
        fields = ("id", "start_time", "end_time", "status")
        read_only_fields = fields


class DoctorDiscoverySerializer(serializers.ModelSerializer):
    """Publicly safe professional summary of an APPROVED doctor for patients."""

    upcoming_slots = serializers.SerializerMethodField()
    patients_seen = serializers.IntegerField(read_only=True)
    completed_visits = serializers.IntegerField(read_only=True)
    recently_online = serializers.SerializerMethodField()

    def get_recently_online(self, obj):
        return obj.pk in self.context.get("recent", ())

    class Meta:
        model = DoctorProfile
        fields = (
            "id",
            "full_name",
            "specialization",
            "qualification",
            "years_of_experience",
            "patients_seen",
            "completed_visits",
            "professional_bio",
            "verification_status",
            "upcoming_slots",
            "recently_online",
        )
        read_only_fields = fields

    def get_upcoming_slots(self, obj: DoctorProfile):
        if hasattr(obj, "open_slots"):
            return PublicSlotSerializer(obj.open_slots, many=True).data
        now = timezone.now()
        slots = obj.availability_slots.filter(
            is_deleted=False,
            status=DoctorAvailabilitySlot.SlotStatus.OPEN,
            start_time__gt=now,
        ).order_by("start_time")
        return PublicSlotSerializer(slots, many=True).data


class ConsultationCreateSerializer(serializers.Serializer):
    """Input serializer for patient consultation booking requests."""

    slot_id = serializers.UUIDField(required=True)
    reason = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
        default="",
    )


class DoctorNoteSerializer(serializers.Serializer):
    """Optional note when a doctor accepts or declines a consultation."""

    note = serializers.CharField(required=False, allow_blank=True, max_length=1000, default="")


class CompletionSerializer(serializers.Serializer):
    summary = serializers.CharField(required=False, allow_blank=True, default="", max_length=4000)


class ConsultationSerializer(serializers.ModelSerializer):
    """Read-only representation of a consultation for the patient or assigned doctor."""

    patient_name = serializers.SerializerMethodField()
    active_call_id = serializers.UUIDField(read_only=True)
    doctor_name = serializers.CharField(source="doctor.full_name", read_only=True)
    doctor_specialization = serializers.CharField(source="doctor.specialization", read_only=True)
    slot_start_time = serializers.DateTimeField(source="slot.start_time", read_only=True)
    slot_end_time = serializers.DateTimeField(source="slot.end_time", read_only=True)

    class Meta:
        model = Consultation
        fields = (
            "id",
            "patient_name",
            "active_call_id",
            "doctor_id",
            "doctor_name",
            "doctor_specialization",
            "slot_id",
            "slot_start_time",
            "slot_end_time",
            "reason",
            "status",
            "doctor_response_note",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_patient_name(self, obj: Consultation) -> str:
        profile = getattr(obj.patient, "patient_profile", None)
        if profile and profile.full_name:
            return profile.full_name
        full = f"{obj.patient.first_name} {obj.patient.last_name}".strip()
        return full or obj.patient.username


class AdminConsultationSerializer(ConsultationSerializer):
    """Limit dashboard listings to scheduling metadata."""

    class Meta(ConsultationSerializer.Meta):
        fields = tuple(field for field in ConsultationSerializer.Meta.fields
                       if field not in {"reason", "doctor_response_note"})


class CallSessionSerializer(serializers.ModelSerializer):
    """Read-only metadata serializer for CallSession."""

    class Meta:
        model = CallSession
        fields = (
            "id",
            "consultation_id",
            "initiated_by_id",
            "status",
            "started_at",
            "connected_at",
            "ended_at",
            "end_reason",
        )
        read_only_fields = fields
