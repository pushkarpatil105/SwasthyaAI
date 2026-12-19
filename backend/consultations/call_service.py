"""Authorization, time-window, ICE config, and CallSession lifecycle helpers."""

import base64
import hashlib
import hmac
import time
from datetime import timedelta
from typing import Optional

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import User
from notifications.services import _dispatch_to_channel_layer, user_notification_group
from profiles.models import DoctorProfile

from .models import CallSession, Consultation


class CallAccessError(Exception):
    """Raised when a user is not authorized or outside the consultation call window."""

    def __init__(self, message: str, status_code: int = 403):
        super().__init__(message)
        self.status_code = status_code


def authorize_call_participant(user, consultation_id, *, ending=False) -> Consultation:
    """
    Verify user is an active participant of an ACCEPTED consultation within
    the permitted call window.
    """
    if user is None or not user.is_authenticated or not user.is_active:
        raise CallAccessError("Authentication required.", status_code=401)

    consultation = (
        Consultation.objects.select_related("patient", "doctor", "doctor__user", "slot")
        .filter(id=consultation_id)
        .first()
    )
    return check_call_access(user, consultation, ending=ending)


def check_call_access(user, consultation, *, ending=False):
    if consultation is None:
        raise CallAccessError("Consultation not found.", status_code=404)

    is_patient = user.role == User.Role.PATIENT and consultation.patient_id == user.id and consultation.patient.is_active
    is_assigned_approved_doctor = (
        user.role == User.Role.DOCTOR
        and user.is_verified
        and consultation.doctor.user_id == user.id
        and consultation.doctor.user.is_active
        and consultation.doctor.user.is_verified
        and consultation.doctor.verification_status == DoctorProfile.VerificationStatus.APPROVED
    )
    if not (is_patient or is_assigned_approved_doctor):
        raise CallAccessError("You are not an authorized participant for this consultation.", status_code=403)

    if consultation.status != Consultation.ConsultationStatus.ACCEPTED:
        raise CallAccessError(
            "Video calls are only permitted for ACCEPTED consultations.",
            status_code=400,
        )

    # An authorized participant must still be able to hang up after the grace period.
    if ending:
        return consultation
    now = timezone.now()
    window_start = consultation.slot.start_time - timedelta(
        minutes=settings.CONSULTATION_CALL_EARLY_MINUTES
    )
    window_end = consultation.slot.end_time + timedelta(
        minutes=settings.CONSULTATION_CALL_GRACE_MINUTES
    )
    if now < window_start or now > window_end:
        raise CallAccessError(
            "This consultation is outside its permitted call window.",
            status_code=400,
        )

    return consultation


def expire_stale_ringing_sessions(consultation: Optional[Consultation] = None) -> dict[str, int]:
    """
    Transition:
      - unanswered RINGING sessions past CALL_RING_TIMEOUT_SECONDS -> MISSED
      - stale CONNECTED sessions past CALL_MAX_DURATION_MINUTES or past slot grace window -> ENDED
    """
    now = timezone.now()
    ring_cutoff = now - timedelta(seconds=settings.CALL_RING_TIMEOUT_SECONDS)
    max_duration_cutoff = now - timedelta(minutes=settings.CALL_MAX_DURATION_MINUTES)

    ring_qs = CallSession.objects.filter(
        status=CallSession.CallStatus.RINGING,
        started_at__lt=ring_cutoff,
    )
    conn_qs = CallSession.objects.filter(
        status=CallSession.CallStatus.CONNECTED,
    ).filter(
        Q(connected_at__lt=max_duration_cutoff)
        | Q(
            consultation__slot__end_time__lt=now
            - timedelta(minutes=settings.CONSULTATION_CALL_GRACE_MINUTES)
        )
    )

    if consultation is not None:
        ring_qs = ring_qs.filter(consultation=consultation)
        conn_qs = conn_qs.filter(consultation=consultation)

    missed_count = ring_qs.update(
        status=CallSession.CallStatus.MISSED,
        ended_at=now,
        end_reason="ring_timeout",
        updated_at=now,
    )
    ended_count = conn_qs.update(
        status=CallSession.CallStatus.ENDED,
        ended_at=now,
        end_reason="max_duration_or_window_expired",
        updated_at=now,
    )
    return {"missed": missed_count, "ended": ended_count}


def get_ice_servers_for_user(user_id: int) -> list[dict]:
    """
    Build WebRTC ICE server configuration from environment variables.
    If WEBRTC_TURN_SECRET is configured, generates short-lived HMAC-SHA1 TURN
    credentials instead of exposing permanent TURN secrets.
    """
    ice_servers: list[dict] = []
    if settings.WEBRTC_STUN_URLS:
        ice_servers.append({"urls": settings.WEBRTC_STUN_URLS})

    if settings.WEBRTC_TURN_URLS:
        if settings.WEBRTC_TURN_SECRET:
            expiry = int(time.time()) + 3600
            username = f"{expiry}:{user_id}"
            digest = hmac.new(
                settings.WEBRTC_TURN_SECRET.encode("utf-8"),
                username.encode("utf-8"),
                hashlib.sha1,
            ).digest()
            credential = base64.b64encode(digest).decode("utf-8")
            ice_servers.append(
                {
                    "urls": settings.WEBRTC_TURN_URLS,
                    "username": username,
                    "credential": credential,
                }
            )
        elif settings.WEBRTC_TURN_USERNAME and settings.WEBRTC_TURN_CREDENTIAL:
            ice_servers.append(
                {
                    "urls": settings.WEBRTC_TURN_URLS,
                    "username": settings.WEBRTC_TURN_USERNAME,
                    "credential": settings.WEBRTC_TURN_CREDENTIAL,
                }
            )
    return ice_servers


def transition_call_session(
    session_id,
    consultation_id,
    target_status: str,
    end_reason: str = "",
    *,
    actor,
) -> Optional[CallSession]:
    """Validate and persist a CallSession state transition inside a DB transaction."""
    valid_transitions = {
        CallSession.CallStatus.RINGING: {
            CallSession.CallStatus.CONNECTED,
            CallSession.CallStatus.ENDED,
            CallSession.CallStatus.MISSED,
            CallSession.CallStatus.FAILED,
        },
        CallSession.CallStatus.CONNECTED: {
            CallSession.CallStatus.ENDED,
            CallSession.CallStatus.FAILED,
        },
    }

    with transaction.atomic():
        session = (
            CallSession.objects.select_for_update()
            .filter(id=session_id, consultation_id=consultation_id)
            .first()
        )
        if session is None:
            return None
        if target_status == CallSession.CallStatus.ENDED and end_reason == "ended" and session.ended_at:
            return session
        declined = target_status == CallSession.CallStatus.ENDED and end_reason == "rejected"
        if declined:
            if session.initiated_by_id == actor.id:
                raise ValueError("Only the person receiving the call can decline it.")
            cutoff = timezone.now() - timedelta(seconds=settings.CALL_RING_TIMEOUT_SECONDS)
            if session.status != CallSession.CallStatus.RINGING or session.started_at < cutoff:
                raise ValueError("This call is no longer ringing.")
        allowed = valid_transitions.get(session.status, set())
        if target_status not in allowed:
            raise ValueError(f"Invalid call transition: {session.status} -> {target_status}.")

        now = timezone.now()
        session.status = target_status
        if target_status == CallSession.CallStatus.CONNECTED:
            session.connected_at = now
        if target_status in {
            CallSession.CallStatus.ENDED,
            CallSession.CallStatus.MISSED,
            CallSession.CallStatus.FAILED,
        }:
            session.ended_at = now
            if end_reason:
                session.end_reason = end_reason[:120]
        session.save()
        if declined:
            # A fast decline can precede the caller joining the signaling room.
            group = user_notification_group(session.initiated_by_id)
            payload = {
                "event": "call_declined",
                "consultation_id": str(session.consultation_id),
                "session_id": str(session.id),
                "sender_role": actor.role,
            }
            transaction.on_commit(lambda: _dispatch_to_channel_layer(group, payload))
        return session
