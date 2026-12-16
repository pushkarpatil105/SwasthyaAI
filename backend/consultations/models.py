"""Models for doctor availability slots and patient consultations."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class DoctorAvailabilitySlot(models.Model):
    """Date-specific consultation time slot created by an APPROVED doctor."""

    class SlotStatus(models.TextChoices):
        OPEN = "OPEN", "Open"
        HELD = "HELD", "Held"
        BOOKED = "BOOKED", "Booked"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor = models.ForeignKey(
        "profiles.DoctorProfile",
        on_delete=models.CASCADE,
        related_name="availability_slots",
    )
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=SlotStatus.choices,
        default=SlotStatus.OPEN,
    )
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("start_time",)
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="slot_end_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"Slot({self.doctor_id}, {self.start_time.isoformat()}, {self.status})"


class Consultation(models.Model):
    """Consultation request / booking linking a patient, approved doctor, and slot."""

    class ConsultationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patient_consultations",
    )
    doctor = models.ForeignKey(
        "profiles.DoctorProfile",
        on_delete=models.CASCADE,
        related_name="doctor_consultations",
    )
    slot = models.ForeignKey(
        DoctorAvailabilitySlot,
        on_delete=models.PROTECT,
        related_name="consultations",
    )
    reason = models.TextField(max_length=1000, blank=True)
    status = models.CharField(
        max_length=20,
        choices=ConsultationStatus.choices,
        default=ConsultationStatus.PENDING,
    )
    doctor_response_note = models.TextField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=Q(status__in=["PENDING", "ACCEPTED"]),
                name="unique_active_consultation_per_slot",
            ),
        ]

    def __str__(self) -> str:
        return f"Consultation({self.id}, {self.status})"


class CallSession(models.Model):
    """Metadata for a one-to-one WebRTC audio/video consultation call (no media/SDP stored)."""

    class CallStatus(models.TextChoices):
        RINGING = "RINGING", "Ringing"
        CONNECTED = "CONNECTED", "Connected"
        ENDED = "ENDED", "Ended"
        MISSED = "MISSED", "Missed"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    consultation = models.ForeignKey(
        Consultation,
        on_delete=models.CASCADE,
        related_name="call_sessions",
    )
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="initiated_call_sessions",
    )
    status = models.CharField(
        max_length=20,
        choices=CallStatus.choices,
        default=CallStatus.RINGING,
    )
    started_at = models.DateTimeField(auto_now_add=True)
    connected_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.CharField(max_length=120, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(
                fields=["consultation"],
                condition=Q(status__in=["RINGING", "CONNECTED"]),
                name="unique_active_call_per_consultation",
            ),
        ]

    def __str__(self) -> str:
        return f"CallSession({self.id}, consultation={self.consultation_id}, {self.status})"
