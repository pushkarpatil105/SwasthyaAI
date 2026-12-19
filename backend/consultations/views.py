"""REST API views for availability, doctor discovery, and consultation booking."""

import logging
from uuid import UUID

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole, IsPatient
from health_records.models import HealthRecord
from notifications.models import Notification
from notifications.presence import recent_doctors
from notifications.services import _dispatch_to_channel_layer, notify_user, user_notification_group
from profiles.models import DoctorProfile

from .call_service import (
    CallAccessError,
    authorize_call_participant,
    expire_stale_ringing_sessions,
    get_ice_servers_for_user,
    transition_call_session,
)
from .consumers import call_room_group
from .models import CallSession, Consultation, DoctorAvailabilitySlot

logger = logging.getLogger(__name__)


def _dispatch_call_end_to_room(room_group: str, session_id: str, sender_id: int, reason: str) -> None:
    """Relay committed REST call terminations to the consultation signaling socket."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            room_group,
            {
                "type": "signal_message",
                "sender_channel": None,
                "payload": {
                    "type": "CALL_REJECT" if reason == "rejected" else "CALL_END",
                    "session_id": session_id,
                    "sender_id": sender_id,
                    "reason": reason,
                },
            },
        )
    except Exception:
        logger.warning("Failed to broadcast call termination to %s.", room_group)
from .permissions import IsApprovedDoctor
from .serializers import (
    AdminConsultationSerializer,
    CompletionSerializer,
    CallSessionSerializer,
    ConsultationCreateSerializer,
    ConsultationSerializer,
    DoctorAvailabilitySlotSerializer,
    DoctorDiscoverySerializer,
    DoctorNoteSerializer,
    PublicSlotSerializer,
)


def _close_calls(consultation, actor, reason):
    """Called inside the transaction that closes the locked appointment."""
    now = timezone.now()
    active = CallSession.objects.select_for_update().filter(
        consultation=consultation, status__in=["RINGING", "CONNECTED"],
    )
    for session in active:
        session.status = CallSession.CallStatus.ENDED
        session.ended_at = now
        session.end_reason = reason
        session.save(update_fields=["status", "ended_at", "end_reason", "updated_at"])
        transaction.on_commit(lambda sid=str(session.id): _dispatch_call_end_to_room(
            call_room_group(str(consultation.id)), sid, actor.id, reason,
        ))
        _clear_ring(consultation, session)


def _clear_ring(consultation, session):
    recipient = consultation.patient_id if session.initiated_by_id != consultation.patient_id else consultation.doctor.user_id
    payload = {"event": "call_ended", "session_id": str(session.id), "consultation_id": str(consultation.id)}
    transaction.on_commit(lambda: _dispatch_to_channel_layer(user_notification_group(recipient), payload))


class DoctorAvailabilityListCreateView(APIView):
    """GET / POST /api/consultations/availability/ — Approved doctor's own slots."""

    permission_classes = [IsApprovedDoctor]

    def get(self, request: Request) -> Response:
        profile = request.user.doctor_profile
        slots = DoctorAvailabilitySlot.objects.filter(
            doctor=profile,
            is_deleted=False,
        ).order_by("start_time")
        return Response(DoctorAvailabilitySlotSerializer(slots, many=True).data)

    def post(self, request: Request) -> Response:
        profile = request.user.doctor_profile
        with transaction.atomic():
            serializer = DoctorAvailabilitySlotSerializer(
                data=request.data,
                context={"doctor_profile": profile},
            )
            serializer.is_valid(raise_exception=True)
            try:
                slot = serializer.save(doctor=profile)
            except Exception:
                logger.exception(
                    "Unexpected error creating availability slot for doctor_id=%s",
                    profile.id,
                )
                return Response(
                    {"detail": "Unable to create availability slot due to a server error."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
        return Response(DoctorAvailabilitySlotSerializer(slot).data, status=status.HTTP_201_CREATED)


class DoctorAvailabilityDetailView(APIView):
    """PATCH / DELETE /api/consultations/availability/<slot_id>/ — Edit or delete slot safely."""

    permission_classes = [IsApprovedDoctor]

    def patch(self, request: Request, slot_id) -> Response:
        profile = request.user.doctor_profile
        with transaction.atomic():
            slot = get_object_or_404(
                DoctorAvailabilitySlot.objects.select_for_update(),
                id=slot_id,
                doctor=profile,
                is_deleted=False,
            )
            has_active_consultation = Consultation.objects.filter(
                slot=slot,
                status__in=[
                    Consultation.ConsultationStatus.PENDING,
                    Consultation.ConsultationStatus.ACCEPTED,
                ],
            ).exists()
            if has_active_consultation:
                return Response(
                    {
                        "detail": (
                            "This slot has an active pending or accepted consultation. "
                            "Decline or cancel the consultation first."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if slot.status != DoctorAvailabilitySlot.SlotStatus.OPEN:
                return Response(
                    {"detail": f"{slot.status} slots cannot be edited."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if slot.start_time <= timezone.now():
                return Response(
                    {"detail": "Past availability slots cannot be modified."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            serializer = DoctorAvailabilitySlotSerializer(
                slot,
                data=request.data,
                partial=True,
                context={"doctor_profile": profile},
            )
            serializer.is_valid(raise_exception=True)
            slot = serializer.save()
        return Response(DoctorAvailabilitySlotSerializer(slot).data, status=status.HTTP_200_OK)

    def delete(self, request: Request, slot_id) -> Response:
        profile = request.user.doctor_profile
        with transaction.atomic():
            slot = get_object_or_404(
                DoctorAvailabilitySlot.objects.select_for_update(),
                id=slot_id,
                doctor=profile,
                is_deleted=False,
            )
            active_consultations = list(
                Consultation.objects.select_for_update()
                .select_related("patient")
                .filter(
                    slot=slot,
                    status__in=[
                        Consultation.ConsultationStatus.PENDING,
                        Consultation.ConsultationStatus.ACCEPTED,
                    ],
                )
            )

            now = timezone.now()
            slot_label = slot.start_time.strftime("%Y-%m-%d %H:%M UTC")
            for consultation in active_consultations:
                was_accepted = consultation.status == Consultation.ConsultationStatus.ACCEPTED
                consultation.status = Consultation.ConsultationStatus.CANCELLED
                consultation.save(update_fields=["status", "updated_at"])

                _close_calls(consultation, request.user, "slot_deleted_by_doctor")

                msg = (
                    f"{profile.full_name} cancelled your accepted appointment scheduled for {slot_label}."
                    if was_accepted
                    else f"{profile.full_name} cancelled the consultation slot for your pending request ({slot_label})."
                )
                notify_user(
                    recipient=consultation.patient,
                    notification_type=Notification.NotificationType.CONSULTATION_CANCELLED,
                    title="Consultation Cancelled by Doctor",
                    message=msg,
                    related_consultation_id=consultation.id,
                )

            if Consultation.objects.filter(slot=slot).exists():
                slot.status = DoctorAvailabilitySlot.SlotStatus.CANCELLED
                slot.is_deleted = True
                slot.save(update_fields=["status", "is_deleted", "updated_at"])
                detail = (
                    f"Slot removed and {len(active_consultations)} active consultation(s) cancelled. Affected patients have been notified."
                    if active_consultations
                    else "Slot removed while preserving historical consultation records."
                )
                return Response(
                    {
                        "detail": detail,
                        "archived": True,
                        "cancelled_consultations": len(active_consultations),
                    },
                    status=status.HTTP_200_OK,
                )

            slot.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


def discoverable_doctors():
    return DoctorProfile.objects.filter(
        verification_status=DoctorProfile.VerificationStatus.APPROVED,
        user__is_verified=True,
        user__is_active=True,
    ).annotate(
        completed_visits=Count(
            "doctor_consultations",
            filter=Q(doctor_consultations__status=Consultation.ConsultationStatus.COMPLETED),
        ),
        patients_seen=Count(
            "doctor_consultations__patient_id",
            filter=Q(doctor_consultations__status=Consultation.ConsultationStatus.COMPLETED),
            distinct=True,
        )
    )


class DoctorDiscoveryListView(APIView):
    """GET /api/consultations/doctors/ — Patient-only list of APPROVED doctors."""

    permission_classes = [IsPatient]

    def get(self, request: Request) -> Response:
        qs = discoverable_doctors().prefetch_related(Prefetch(
            "availability_slots",
            queryset=DoctorAvailabilitySlot.objects.filter(
                is_deleted=False, status=DoctorAvailabilitySlot.SlotStatus.OPEN,
                start_time__gt=timezone.now(),
            ).order_by("start_time"),
            to_attr="open_slots",
        ))

        specialization = request.query_params.get("specialization", "").strip()
        if specialization:
            qs = qs.filter(specialization__icontains=specialization)

        return Response(DoctorDiscoverySerializer(
            qs, many=True, context={"recent": recent_doctors(qs)}
        ).data, status=status.HTTP_200_OK)


class DoctorDiscoveryDetailView(APIView):
    """GET /api/consultations/doctors/<doctor_id>/ — Patient-only public detail of an APPROVED doctor."""

    permission_classes = [IsPatient]

    def get(self, request: Request, doctor_id: int) -> Response:
        doctor = get_object_or_404(discoverable_doctors(), id=doctor_id)
        return Response(DoctorDiscoverySerializer(
            doctor, context={"recent": recent_doctors([doctor])}
        ).data, status=status.HTTP_200_OK)


class DoctorDiscoverySlotsView(APIView):
    """GET /api/consultations/doctors/<doctor_id>/slots/ — Patient-only upcoming OPEN slots."""

    permission_classes = [IsPatient]

    def get(self, request: Request, doctor_id: int) -> Response:
        doctor = get_object_or_404(
            DoctorProfile,
            id=doctor_id,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
            user__is_verified=True,
            user__is_active=True,
        )
        slots = doctor.availability_slots.filter(
            is_deleted=False,
            status=DoctorAvailabilitySlot.SlotStatus.OPEN,
            start_time__gt=timezone.now(),
        ).order_by("start_time")
        return Response(PublicSlotSerializer(slots, many=True).data, status=status.HTTP_200_OK)


class ConsultationListCreateView(APIView):
    """GET (patient or approved doctor) / POST (patient) /api/consultations/."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        user = request.user
        if user.role == User.Role.PATIENT:
            active = CallSession.objects.filter(
                consultation_id=OuterRef("pk"), status__in=["RINGING", "CONNECTED"],
            ).values("id")[:1]
            qs = Consultation.objects.filter(patient=user).select_related(
                "doctor", "slot", "patient__patient_profile",
            ).annotate(active_call_id=active)
            return Response(ConsultationSerializer(qs, many=True).data)

        if user.role == User.Role.DOCTOR and user.is_verified:
            profile = DoctorProfile.objects.filter(
                user=user,
                verification_status=DoctorProfile.VerificationStatus.APPROVED,
            ).first()
            if profile:
                qs = Consultation.objects.filter(doctor=profile).select_related("doctor", "slot", "patient")
                return Response(ConsultationSerializer(qs, many=True).data)

        return Response(
            {"detail": "You do not have permission to view consultations."},
            status=status.HTTP_403_FORBIDDEN,
        )

    def post(self, request: Request) -> Response:
        if request.user.role != User.Role.PATIENT:
            return Response(
                {"detail": "Only patients can request consultations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ConsultationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        slot_id = serializer.validated_data["slot_id"]
        reason = serializer.validated_data.get("reason", "").strip()

        try:
            with transaction.atomic():
                slot = get_object_or_404(
                    DoctorAvailabilitySlot.objects.select_for_update().select_related("doctor", "doctor__user"),
                    id=slot_id,
                )
                if (slot.doctor.verification_status != DoctorProfile.VerificationStatus.APPROVED
                        or not slot.doctor.user.is_verified or not slot.doctor.user.is_active):
                    return Response(
                        {"detail": "Selected doctor is not approved for consultations."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if slot.doctor.user_id == request.user.id:
                    return Response(
                        {"detail": "You cannot book your own availability slot."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if slot.is_deleted or slot.status != DoctorAvailabilitySlot.SlotStatus.OPEN:
                    return Response(
                        {"detail": "This time slot is no longer available."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if slot.start_time <= timezone.now():
                    return Response(
                        {"detail": "Cannot book a time slot in the past."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                slot.status = DoctorAvailabilitySlot.SlotStatus.HELD
                slot.save(update_fields=["status", "updated_at"])

                consultation = Consultation.objects.create(
                    patient=request.user,
                    doctor=slot.doctor,
                    slot=slot,
                    reason=reason,
                    status=Consultation.ConsultationStatus.PENDING,
                )
                notify_user(
                    recipient=slot.doctor.user,
                    notification_type=Notification.NotificationType.CONSULTATION_REQUESTED,
                    title="New Consultation Request",
                    message="A patient has requested a consultation for one of your open slots.",
                    related_consultation_id=consultation.id,
                )
        except IntegrityError:
            return Response(
                {"detail": "This time slot was just booked by another patient."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(ConsultationSerializer(consultation).data, status=status.HTTP_201_CREATED)


class ConsultationDetailView(APIView):
    """GET /api/consultations/<consultation_id>/ — Owning patient or assigned approved doctor."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request, consultation_id) -> Response:
        user = request.user
        if user.role == User.Role.PATIENT:
            consultation = get_object_or_404(
                Consultation.objects.select_related("doctor", "slot", "patient"),
                id=consultation_id,
                patient=user,
            )
            return Response(ConsultationSerializer(consultation).data)

        if user.role == User.Role.DOCTOR and user.is_verified:
            consultation = get_object_or_404(
                Consultation.objects.select_related("doctor", "slot", "patient"),
                id=consultation_id,
                doctor__user=user,
                doctor__verification_status=DoctorProfile.VerificationStatus.APPROVED,
            )
            return Response(ConsultationSerializer(consultation).data)

        return Response({"detail": "Access denied."}, status=status.HTTP_403_FORBIDDEN)


class ConsultationAcceptView(APIView):
    """POST /api/consultations/<consultation_id>/accept/ — Assigned approved doctor accepts."""

    permission_classes = [IsApprovedDoctor]

    def post(self, request: Request, consultation_id) -> Response:
        note_ser = DoctorNoteSerializer(data=request.data)
        note_ser.is_valid(raise_exception=True)
        note = note_ser.validated_data.get("note", "").strip()

        with transaction.atomic():
            consultation = get_object_or_404(
                Consultation.objects.select_for_update().select_related("slot", "doctor", "patient"),
                id=consultation_id,
                doctor=request.user.doctor_profile,
            )
            if consultation.status != Consultation.ConsultationStatus.PENDING:
                return Response(
                    {"detail": "Only PENDING consultations can be accepted."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            slot = DoctorAvailabilitySlot.objects.select_for_update().get(id=consultation.slot_id)
            slot.status = DoctorAvailabilitySlot.SlotStatus.BOOKED
            slot.save(update_fields=["status", "updated_at"])

            consultation.status = Consultation.ConsultationStatus.ACCEPTED
            if note:
                consultation.doctor_response_note = note
            consultation.save(update_fields=["status", "doctor_response_note", "updated_at"])
            notify_user(
                recipient=consultation.patient,
                notification_type=Notification.NotificationType.CONSULTATION_ACCEPTED,
                title="Consultation Accepted",
                message=f"{consultation.doctor.full_name} accepted your consultation request.",
                related_consultation_id=consultation.id,
            )

        return Response(ConsultationSerializer(consultation).data, status=status.HTTP_200_OK)


class ConsultationDeclineView(APIView):
    """POST /api/consultations/<consultation_id>/decline/ — Assigned approved doctor declines."""

    permission_classes = [IsApprovedDoctor]

    def post(self, request: Request, consultation_id) -> Response:
        note_ser = DoctorNoteSerializer(data=request.data)
        note_ser.is_valid(raise_exception=True)
        note = note_ser.validated_data.get("note", "").strip()

        with transaction.atomic():
            consultation = get_object_or_404(
                Consultation.objects.select_for_update().select_related("slot", "doctor", "patient"),
                id=consultation_id,
                doctor=request.user.doctor_profile,
            )
            if consultation.status != Consultation.ConsultationStatus.PENDING:
                return Response(
                    {"detail": "Only PENDING consultations can be declined."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            slot = DoctorAvailabilitySlot.objects.select_for_update().get(id=consultation.slot_id)
            if slot.start_time > timezone.now():
                slot.status = DoctorAvailabilitySlot.SlotStatus.OPEN
            else:
                slot.status = DoctorAvailabilitySlot.SlotStatus.CANCELLED
            slot.save(update_fields=["status", "updated_at"])

            consultation.status = Consultation.ConsultationStatus.DECLINED
            if note:
                consultation.doctor_response_note = note
            consultation.save(update_fields=["status", "doctor_response_note", "updated_at"])
            notify_user(
                recipient=consultation.patient,
                notification_type=Notification.NotificationType.CONSULTATION_DECLINED,
                title="Consultation Declined",
                message=f"{consultation.doctor.full_name} declined your consultation request.",
                related_consultation_id=consultation.id,
            )

        return Response(ConsultationSerializer(consultation).data, status=status.HTTP_200_OK)


class ConsultationCancelView(APIView):
    """POST /api/consultations/<consultation_id>/cancel/ — Owning patient cancels."""

    permission_classes = [IsPatient]

    def post(self, request: Request, consultation_id) -> Response:
        with transaction.atomic():
            consultation = get_object_or_404(
                Consultation.objects.select_for_update().select_related("slot", "doctor", "patient"),
                id=consultation_id,
                patient=request.user,
            )
            now = timezone.now()
            if consultation.status not in {
                Consultation.ConsultationStatus.PENDING, Consultation.ConsultationStatus.ACCEPTED,
            }:
                return Response(
                    {"detail": f"Consultations in {consultation.status} status cannot be cancelled."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            slot = DoctorAvailabilitySlot.objects.select_for_update().get(id=consultation.slot_id)
            if slot.start_time > now:
                slot.status = DoctorAvailabilitySlot.SlotStatus.OPEN
            else:
                slot.status = DoctorAvailabilitySlot.SlotStatus.CANCELLED
            slot.save(update_fields=["status", "updated_at"])

            _close_calls(consultation, request.user, "visit_cancelled")
            consultation.status = Consultation.ConsultationStatus.CANCELLED
            consultation.save(update_fields=["status", "updated_at"])
            notify_user(
                recipient=consultation.doctor.user,
                notification_type=Notification.NotificationType.CONSULTATION_CANCELLED,
                title="Consultation Cancelled",
                message="The patient cancelled this consultation.",
                related_consultation_id=consultation.id,
            )

        return Response(ConsultationSerializer(consultation).data, status=status.HTTP_200_OK)


class ConsultationCompleteView(APIView):
    """POST /api/consultations/<consultation_id>/complete/ — Assigned doctor marks COMPLETED."""

    permission_classes = [IsApprovedDoctor]

    def post(self, request: Request, consultation_id) -> Response:
        serializer = CompletionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        summary = serializer.validated_data["summary"]
        with transaction.atomic():
            consultation = get_object_or_404(
                Consultation.objects.select_for_update().select_related("slot", "doctor", "patient"),
                id=consultation_id,
                doctor=request.user.doctor_profile,
            )
            if consultation.status != Consultation.ConsultationStatus.ACCEPTED:
                return Response(
                    {"detail": "Only ACCEPTED consultations can be marked as COMPLETED."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if timezone.now() < consultation.slot.end_time:
                return Response(
                    {"detail": "Consultations can only be marked completed after their scheduled end time."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            _close_calls(consultation, request.user, "visit_completed")
            consultation.status = Consultation.ConsultationStatus.COMPLETED
            consultation.save(update_fields=["status", "updated_at"])
            if summary:
                # Patient-owned copy, independent from the booking and its operational audit.
                HealthRecord.objects.create(
                    patient=consultation.patient,
                    record_type=HealthRecord.RecordType.OTHER,
                    record_date=timezone.localdate(consultation.slot.start_time),
                    title=f"Visit summary · {consultation.doctor.full_name}",
                    healthcare_provider=consultation.doctor.full_name,
                    description=summary,
                )
            notify_user(
                recipient=consultation.patient,
                notification_type=Notification.NotificationType.CONSULTATION_COMPLETED,
                title="Consultation Completed",
                message=(f"Your consultation with {consultation.doctor.full_name} is complete."
                         + (" Open Health records for your summary." if summary else "")),
                related_consultation_id=consultation.id,
            )

        return Response(ConsultationSerializer(consultation).data, status=status.HTTP_200_OK)


class DoctorConsultationQueueView(APIView):
    """GET /api/consultations/queue/ — Approved doctor's live PENDING queue (oldest first)."""

    permission_classes = [IsApprovedDoctor]

    def get(self, request: Request) -> Response:
        pending = (
            Consultation.objects.filter(
                doctor=request.user.doctor_profile,
                status=Consultation.ConsultationStatus.PENDING,
            )
            .select_related("doctor", "slot", "patient")
            .order_by("created_at")
        )
        return Response(ConsultationSerializer(pending, many=True).data, status=status.HTTP_200_OK)


class ConsultationCallConfigView(APIView):
    """GET /api/consultations/<id>/call/config/ — ICE servers, call window, active session."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request, consultation_id) -> Response:
        try:
            consultation = authorize_call_participant(request.user, consultation_id)
        except CallAccessError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        expire_stale_ringing_sessions(consultation)
        active = CallSession.objects.filter(
            consultation=consultation,
            status__in=[CallSession.CallStatus.RINGING, CallSession.CallStatus.CONNECTED],
        ).first()

        return Response(
            {
                "consultation": ConsultationSerializer(consultation).data,
                "ice_servers": get_ice_servers_for_user(request.user.id),
                "call_window": {
                    "early_minutes": settings.CONSULTATION_CALL_EARLY_MINUTES,
                    "grace_minutes": settings.CONSULTATION_CALL_GRACE_MINUTES,
                    "ring_timeout_seconds": settings.CALL_RING_TIMEOUT_SECONDS,
                },
                "active_session": CallSessionSerializer(active).data if active else None,
            },
            status=status.HTTP_200_OK,
        )


class ConsultationCallSessionsView(APIView):
    """GET /api/consultations/<id>/call/sessions/ — Participant-only call session history."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request, consultation_id) -> Response:
        user = request.user
        consultation = get_object_or_404(
            Consultation.objects.select_related("doctor", "doctor__user"),
            id=consultation_id,
        )
        is_participant = (
            (user.role == User.Role.PATIENT and consultation.patient_id == user.id)
            or (
                user.role == User.Role.DOCTOR
                and user.is_verified
                and consultation.doctor.user_id == user.id
                and consultation.doctor.verification_status == DoctorProfile.VerificationStatus.APPROVED
            )
        )
        if not is_participant:
            return Response({"detail": "Access denied."}, status=status.HTTP_403_FORBIDDEN)

        expire_stale_ringing_sessions(consultation)
        sessions = CallSession.objects.filter(consultation=consultation)
        if "session_id" in request.query_params:
            try:
                sessions = sessions.filter(pk=UUID(request.query_params["session_id"]))
            except ValueError:
                return Response({"detail": "Invalid session ID."}, status=400)
        return Response(CallSessionSerializer(sessions, many=True).data, status=status.HTTP_200_OK)


class ConsultationCallStartView(APIView):
    """POST /api/consultations/<id>/call/start/ — Initiate a RINGING call session."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, consultation_id) -> Response:
        try:
            consultation = authorize_call_participant(request.user, consultation_id)
        except CallAccessError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        try:
            with transaction.atomic():
                locked = Consultation.objects.select_for_update().get(id=consultation.id)
                if locked.status != Consultation.ConsultationStatus.ACCEPTED:
                    return Response({"detail": "This consultation is closed."}, status=400)
                expire_stale_ringing_sessions(consultation)

                existing = CallSession.objects.filter(
                    consultation=consultation,
                    status__in=[CallSession.CallStatus.RINGING, CallSession.CallStatus.CONNECTED],
                ).first()
                if existing is not None:
                    return Response(
                        {
                            "detail": "An active call session already exists for this consultation.",
                            "active_session": CallSessionSerializer(existing).data,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                session = CallSession.objects.create(
                    consultation=consultation,
                    initiated_by=request.user,
                    status=CallSession.CallStatus.RINGING,
                )

                other_user = (
                    consultation.doctor.user
                    if request.user.id == consultation.patient_id
                    else consultation.patient
                )
                caller_name = (
                    f"{request.user.first_name} {request.user.last_name}".strip()
                    or request.user.username
                )
                group_name = user_notification_group(other_user.id)
                payload = {
                    "event": "incoming_call",
                    "ring_timeout_seconds": settings.CALL_RING_TIMEOUT_SECONDS,
                    "consultation_id": str(consultation.id),
                    "session_id": str(session.id),
                    "caller_name": caller_name,
                    "caller_role": request.user.role,
                }
                transaction.on_commit(lambda: _dispatch_to_channel_layer(group_name, payload))
        except IntegrityError:
            return Response(
                {"detail": "An active call session already exists for this consultation."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(CallSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class ConsultationCallTransitionView(APIView):
    """POST /api/consultations/<id>/call/<session_id>/transition/ — Transition call state."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, consultation_id, session_id) -> Response:
        action = str(request.data.get("action", "")).lower().strip()
        try:
            consultation = authorize_call_participant(request.user, consultation_id, ending=action == "end")
        except CallAccessError as exc:
            return Response({"detail": str(exc)}, status=exc.status_code)

        action_map = {
            "accept": (CallSession.CallStatus.CONNECTED, ""),
            "reject": (CallSession.CallStatus.ENDED, "rejected"),
            "end": (CallSession.CallStatus.ENDED, "ended"),
            "fail": (CallSession.CallStatus.FAILED, str(request.data.get("reason", "ice_failed"))[:120]),
            "miss": (CallSession.CallStatus.MISSED, "ring_timeout"),
        }
        if action not in action_map:
            return Response(
                {"detail": "Invalid call transition action."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        target_status, reason = action_map[action]
        try:
            session = transition_call_session(
                session_id, consultation_id, target_status, reason, actor=request.user
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if session is None:
            return Response({"detail": "Call session not found."}, status=status.HTTP_404_NOT_FOUND)
        if action in {"end", "fail"}:
            _clear_ring(consultation, session)
        if action in {"reject", "end", "fail"}:
            transaction.on_commit(lambda: _dispatch_call_end_to_room(
                call_room_group(str(consultation_id)), str(session.id), request.user.id, reason
            ))
        return Response(CallSessionSerializer(session).data, status=status.HTTP_200_OK)


class AdminConsultationListView(APIView):
    """GET /api/consultations/admin/list/ — Admin-only paginated consultation overview."""

    permission_classes = [IsAdminRole]

    def get(self, request: Request) -> Response:
        qs = Consultation.objects.select_related("patient", "doctor", "slot").order_by("-created_at")
        status_filter = request.query_params.get("status", "").strip().upper()
        if status_filter:
            if status_filter not in Consultation.ConsultationStatus.values:
                return Response(
                    {"status": "Invalid consultation status filter."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs.filter(status=status_filter)

        search = request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(doctor__full_name__icontains=search)
                | Q(patient__first_name__icontains=search)
                | Q(patient__last_name__icontains=search)
                | Q(patient__username__icontains=search)
            )

        try:
            page_num = max(1, int(request.query_params.get("page", "1")))
            page_size = min(50, max(1, int(request.query_params.get("page_size", "10"))))
        except ValueError:
            page_num, page_size = 1, 10
        paginator = Paginator(qs, page_size)
        page_obj = paginator.get_page(page_num)
        return Response(
            {
                "results": AdminConsultationSerializer(page_obj.object_list, many=True).data,
                "count": paginator.count,
                "page": page_obj.number,
                "total_pages": paginator.num_pages,
            },
            status=status.HTTP_200_OK,
        )
