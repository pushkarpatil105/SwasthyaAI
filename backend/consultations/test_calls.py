"""Tests for Phase 8: Call authorization, CallSession lifecycle, and WebRTC signaling."""

from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from config.asgi import application
from consultations.models import CallSession, Consultation, DoctorAvailabilitySlot
from notifications.models import WebSocketTicket
from profiles.models import DoctorProfile

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class CallSessionAuthorizationAndLifecycleTests(APITestCase):
    """Verify call authorization, time window, single active session, and transitions."""

    def setUp(self):
        self.patient1 = User.objects.create_user(
            username="call_p1",
            email="call_p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.patient2 = User.objects.create_user(
            username="call_p2",
            email="call_p2@example.com",
            password="StrongPassword123!",
            first_name="Other",
            last_name="Patient",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doc_user = User.objects.create_user(
            username="call_d1",
            email="call_d1@example.com",
            password="StrongPassword123!",
            first_name="Vikram",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        self.doc_profile = DoctorProfile.objects.create(
            user=self.doc_user,
            full_name="Dr. Vikram Mehta",
            phone_number="+919811122233",
            specialization="General Medicine",
            qualification="MBBS, MD",
            medical_registration_number="REG-CALL-01",
            registration_council="MMC",
            years_of_experience=8,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )
        self.other_doc_user = User.objects.create_user(
            username="call_d2",
            email="call_d2@example.com",
            password="StrongPassword123!",
            first_name="Neha",
            last_name="Singh",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        self.other_doc = DoctorProfile.objects.create(
            user=self.other_doc_user,
            full_name="Dr. Neha Singh",
            phone_number="+919811122244",
            specialization="Pediatrics",
            qualification="MBBS",
            medical_registration_number="REG-CALL-02",
            registration_council="MMC",
            years_of_experience=4,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )

        # Slot active right now
        now = timezone.now()
        self.active_slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.doc_profile,
            start_time=now - timedelta(minutes=5),
            end_time=now + timedelta(minutes=25),
            status=DoctorAvailabilitySlot.SlotStatus.BOOKED,
        )
        self.accepted_consultation = Consultation.objects.create(
            patient=self.patient1,
            doctor=self.doc_profile,
            slot=self.active_slot,
            status=Consultation.ConsultationStatus.ACCEPTED,
        )

    def test_authorization_status_and_window_checks(self):
        cfg_url = reverse("consultation-call-config", args=[self.accepted_consultation.id])

        # Assigned patient and approved doctor allowed
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(self.client.get(cfg_url).status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.doc_user)
        self.assertEqual(self.client.get(cfg_url).status_code, status.HTTP_200_OK)

        # Unrelated patient and unrelated doctor rejected
        self.client.force_authenticate(user=self.patient2)
        self.assertEqual(self.client.get(cfg_url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.other_doc_user)
        self.assertEqual(self.client.get(cfg_url).status_code, status.HTTP_403_FORBIDDEN)

        # Unverified doctor rejected
        self.doc_user.is_verified = False
        self.doc_user.save()
        self.client.force_authenticate(user=self.doc_user)
        self.assertEqual(self.client.get(cfg_url).status_code, status.HTTP_403_FORBIDDEN)
        self.doc_user.is_verified = True
        self.doc_user.save()

        # Non-ACCEPTED consultation rejected
        pend_slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.doc_profile,
            start_time=timezone.now() + timedelta(minutes=5),
            end_time=timezone.now() + timedelta(minutes=35),
            status=DoctorAvailabilitySlot.SlotStatus.HELD,
        )
        pend = Consultation.objects.create(
            patient=self.patient1,
            doctor=self.doc_profile,
            slot=pend_slot,
            status=Consultation.ConsultationStatus.PENDING,
        )
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(
            self.client.get(reverse("consultation-call-config", args=[pend.id])).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Out-of-window consultation rejected
        old_slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.doc_profile,
            start_time=timezone.now() - timedelta(hours=5),
            end_time=timezone.now() - timedelta(hours=4),
            status=DoctorAvailabilitySlot.SlotStatus.BOOKED,
        )
        old_c = Consultation.objects.create(
            patient=self.patient1,
            doctor=self.doc_profile,
            slot=old_slot,
            status=Consultation.ConsultationStatus.ACCEPTED,
        )
        self.assertEqual(
            self.client.get(reverse("consultation-call-config", args=[old_c.id])).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_call_session_lifecycle_and_single_active_session(self):
        start_url = reverse("consultation-call-start", args=[self.accepted_consultation.id])
        sessions_url = reverse("consultation-call-sessions", args=[self.accepted_consultation.id])

        # Patient starts call -> RINGING
        self.client.force_authenticate(user=self.patient1)
        s1 = self.client.post(start_url)
        self.assertEqual(s1.status_code, status.HTTP_201_CREATED)
        sid = s1.data["id"]

        # Duplicate start while RINGING is rejected
        self.assertEqual(self.client.post(start_url).status_code, status.HTTP_400_BAD_REQUEST)

        # Unrelated user cannot retrieve sessions
        self.client.force_authenticate(user=self.patient2)
        self.assertEqual(self.client.get(sessions_url).status_code, status.HTTP_403_FORBIDDEN)

        # Doctor accepts -> CONNECTED, then ends -> ENDED
        trans_url = reverse(
            "consultation-call-transition",
            args=[self.accepted_consultation.id, sid],
        )
        self.client.force_authenticate(user=self.doc_user)
        acc = self.client.post(trans_url, {"action": "accept"}, format="json")
        self.assertEqual(acc.status_code, status.HTTP_200_OK)
        self.assertEqual(acc.data["status"], "CONNECTED")

        end_res = self.client.post(trans_url, {"action": "end"}, format="json")
        self.assertEqual(end_res.status_code, status.HTTP_200_OK)
        self.assertEqual(end_res.data["status"], "ENDED")

        # Invalid transition from ENDED -> CONNECTED rejected
        self.assertEqual(
            self.client.post(trans_url, {"action": "accept"}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_patient_can_clear_stuck_call_and_doctor_can_redial(self):
        visit = self.accepted_consultation
        session = CallSession.objects.create(
            consultation=visit, initiated_by=self.doc_user, status="CONNECTED", connected_at=timezone.now(),
        )
        self.client.force_authenticate(self.patient1)
        rows = self.client.get(reverse("consultation-list-create")).data
        self.assertEqual(rows[0]["active_call_id"], str(session.pk))
        url = reverse("consultation-call-transition", args=[visit.pk, session.pk])
        self.assertEqual(self.client.post(url, {"action": "end"}).status_code, 200)
        self.client.force_authenticate(self.doc_user)
        response = self.client.post(reverse("consultation-call-start", args=[visit.pk]))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.post(url, {"action": "end"}).status_code, 200)
        self.assertTrue(visit.call_sessions.filter(pk=response.data["id"], status="RINGING").exists())

    def test_patient_can_explicitly_close_an_ongoing_visit(self):
        visit = self.accepted_consultation
        session = CallSession.objects.create(consultation=visit, initiated_by=self.doc_user)
        url = reverse("consultation-cancel", args=[visit.pk])
        self.client.force_authenticate(self.patient2)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.force_authenticate(self.patient1)
        self.assertEqual(self.client.post(url).status_code, 200)
        visit.refresh_from_db()
        session.refresh_from_db()
        self.assertEqual(visit.status, "CANCELLED")
        self.assertEqual(session.status, "ENDED")
        self.assertEqual(self.client.post(reverse("consultation-call-start", args=[visit.pk])).status_code, 400)

    def test_only_callee_can_decline_a_ringing_session(self):
        call = self.accepted_consultation
        session = CallSession.objects.create(consultation=call, initiated_by=self.patient1)
        url = reverse("consultation-call-transition", args=[call.id, session.id])
        for user, expected in [(self.patient1, 400), (self.patient2, 403), (self.other_doc_user, 403)]:
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(url, {"action": "reject"}).status_code, expected)
        self.client.force_authenticate(self.doc_user)
        self.assertEqual(self.client.post(url, {"action": "accept"}).status_code, 200)
        self.assertEqual(self.client.post(url, {"action": "reject"}).status_code, 400)
        session.refresh_from_db()
        self.assertEqual(session.status, "CONNECTED")

    def test_ring_timeout_marks_session_missed(self):
        session = CallSession.objects.create(
            consultation=self.accepted_consultation,
            initiated_by=self.patient1,
            status=CallSession.CallStatus.RINGING,
        )
        CallSession.objects.filter(id=session.id).update(
            started_at=timezone.now() - timedelta(minutes=5)
        )
        self.client.force_authenticate(user=self.patient1)
        res = self.client.get(reverse("consultation-call-sessions", args=[self.accepted_consultation.id]))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data[0]["status"], "MISSED")

    def test_cleanup_stale_calls_command_expires_stale_connected_session(self):
        session = CallSession.objects.create(
            consultation=self.accepted_consultation,
            initiated_by=self.patient1,
            status=CallSession.CallStatus.CONNECTED,
            connected_at=timezone.now() - timedelta(hours=4),
        )
        call_command("cleanup_stale_calls")
        session.refresh_from_db()
        self.assertEqual(session.status, CallSession.CallStatus.ENDED)
        self.assertEqual(session.end_reason, "max_duration_or_window_expired")


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class WebRTCSignalingTests(TransactionTestCase):
    """WebSocket signaling authentication, isolation, spoofing prevention, and relay."""

    def setUp(self):
        self.patient = User.objects.create_user(
            username="ws_c_p1",
            email="ws_c_p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.stranger = User.objects.create_user(
            username="ws_c_p2",
            email="ws_c_p2@example.com",
            password="StrongPassword123!",
            first_name="Stranger",
            last_name="User",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doc_user = User.objects.create_user(
            username="ws_c_d1",
            email="ws_c_d1@example.com",
            password="StrongPassword123!",
            first_name="Vikram",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        self.doc = DoctorProfile.objects.create(
            user=self.doc_user,
            full_name="Dr. Vikram Mehta",
            phone_number="+919811122233",
            specialization="General Medicine",
            qualification="MBBS",
            medical_registration_number="REG-WSCALL-01",
            registration_council="MMC",
            years_of_experience=5,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )
        now = timezone.now()
        self.slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.doc,
            start_time=now - timedelta(minutes=5),
            end_time=now + timedelta(minutes=25),
            status=DoctorAvailabilitySlot.SlotStatus.BOOKED,
        )
        self.consultation = Consultation.objects.create(
            patient=self.patient,
            doctor=self.doc,
            slot=self.slot,
            status=Consultation.ConsultationStatus.ACCEPTED,
        )
        self.session = CallSession.objects.create(
            consultation=self.consultation,
            initiated_by=self.patient,
            status=CallSession.CallStatus.RINGING,
        )

    async def _connect(self, user, path):
        ticket = await WebSocketTicket.objects.acreate(
            user=user, expires_at=timezone.now() + timedelta(seconds=60)
        )
        socket = WebsocketCommunicator(
            application, f"{path}?ticket={ticket.token}", headers=[(b"origin", b"http://localhost")]
        )
        self.assertTrue((await socket.connect())[0])
        return socket

    def test_rest_decline_reaches_both_caller_sockets_in_either_direction(self):
        async def run(caller, callee, session):
            cid = self.consultation.id
            sid = str(session.id)
            room = await self._connect(caller, f"/ws/consultations/{cid}/call/")
            inbox = await self._connect(caller, "/ws/notifications/")
            stranger = await self._connect(self.stranger, "/ws/notifications/")
            client = APIClient()
            client.force_authenticate(callee)
            url = reverse("consultation-call-transition", args=[cid, sid])
            try:
                response = await database_sync_to_async(client.post)(url, {"action": "reject"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["status"], "ENDED")
                self.assertEqual(response.data["end_reason"], "rejected")
                signal = await room.receive_json_from()
                self.assertEqual(signal["type"], "CALL_REJECT")
                self.assertEqual(signal["session_id"], sid)
                self.assertEqual(signal["sender_id"], callee.id)
                self.assertEqual(await inbox.receive_json_from(), {
                    "event": "call_declined", "sender_role": callee.role,
                    "consultation_id": str(cid), "session_id": sid,
                })
                replay = await database_sync_to_async(client.post)(url, {"action": "reject"})
                self.assertEqual(replay.status_code, 400)
                for socket in (room, inbox, stranger):
                    self.assertTrue(await socket.receive_nothing())
                client.force_authenticate(caller)
                history = await database_sync_to_async(client.get)(
                    reverse("consultation-call-sessions", args=[cid]), {"session_id": sid}
                )
                self.assertEqual(len(history.data), 1)
                self.assertEqual(history.data[0]["end_reason"], "rejected")
            finally:
                for socket in (room, inbox, stranger):
                    await socket.disconnect()

        async_to_sync(run)(self.patient, self.doc_user, self.session)
        retry = CallSession.objects.create(consultation=self.consultation, initiated_by=self.doc_user)
        async_to_sync(run)(self.doc_user, self.patient, retry)

    def test_signaling_decline_only_from_callee(self):
        async def run():
            path = f"/ws/consultations/{self.consultation.id}/call/"
            caller = await self._connect(self.patient, path)
            callee = await self._connect(self.doc_user, path)
            reject = {"type": "CALL_REJECT", "session_id": str(self.session.id)}
            try:
                await caller.send_json_to(reject)
                self.assertIn("error", await caller.receive_json_from())
                await callee.send_json_to(reject)
                self.assertEqual((await caller.receive_json_from())["type"], "CALL_REJECT")
                self.assertTrue(await callee.receive_nothing())
            finally:
                await caller.disconnect()
                await callee.disconnect()

        async_to_sync(run)()

    def test_signaling_auth_third_user_block_and_peer_relay(self):
        async def run():
            path = f"/ws/consultations/{self.consultation.id}/call/"
            headers = [(b"origin", b"http://localhost")]

            # Unauthenticated rejected
            c_no_auth = WebsocketCommunicator(application, path, headers=headers)
            ok_no, _ = await c_no_auth.connect()
            self.assertFalse(ok_no)

            # Third user rejected
            t_stranger = await WebSocketTicket.objects.acreate(
                user=self.stranger,
                expires_at=timezone.now() + timedelta(seconds=60),
            )
            c_stranger = WebsocketCommunicator(application, f"{path}?ticket={t_stranger.token}", headers=headers)
            ok_str, _ = await c_stranger.connect()
            self.assertFalse(ok_str)

            # Patient and assigned doctor connect
            t_p = await WebSocketTicket.objects.acreate(
                user=self.patient,
                expires_at=timezone.now() + timedelta(seconds=60),
            )
            t_d = await WebSocketTicket.objects.acreate(
                user=self.doc_user,
                expires_at=timezone.now() + timedelta(seconds=60),
            )
            cp = WebsocketCommunicator(application, f"{path}?ticket={t_p.token}", headers=headers)
            cd = WebsocketCommunicator(application, f"{path}?ticket={t_d.token}", headers=headers)
            self.assertTrue((await cp.connect())[0])
            self.assertTrue((await cd.connect())[0])

            # Invalid message type rejected
            await cp.send_json_to({"type": "HACK_EVENT", "session_id": str(self.session.id)})
            err = await cp.receive_json_from()
            self.assertIn("error", err)

            # Doctor sends CALL_ACCEPT + OFFER; server overrides spoofed sender_id
            await cd.send_json_to({
                "type": "CALL_ACCEPT",
                "session_id": str(self.session.id),
                "sender_id": 999999,
            })
            msg_to_p = await cp.receive_json_from()
            self.assertEqual(msg_to_p["type"], "CALL_ACCEPT")
            self.assertEqual(msg_to_p["sender_id"], self.doc_user.id)
            self.assertTrue(await cd.receive_nothing())

            await cp.send_json_to({
                "type": "OFFER",
                "session_id": str(self.session.id),
                "sdp": {"type": "offer", "sdp": "v=0..."},
            })
            offer_to_d = await cd.receive_json_from()
            self.assertEqual(offer_to_d["type"], "OFFER")
            self.assertEqual(offer_to_d["sdp"]["type"], "offer")

            await cp.disconnect()
            await cd.disconnect()

        async_to_sync(run)()
