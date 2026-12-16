"""Tests for Phase 7: Notifications, WebSocket ticket auth, private groups, and consultation queue."""

from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from config.asgi import application
from consultations.models import Consultation, DoctorAvailabilitySlot
from notifications.models import Notification, WebSocketTicket
from profiles.models import DoctorProfile

User = get_user_model()

TEST_CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels.layers.InMemoryChannelLayer",
    }
}


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class NotificationAndQueueTests(APITestCase):
    """Verify notification persistence, isolation, read-state, queue ordering, and integration."""

    def setUp(self):
        self.patient = User.objects.create_user(
            username="n_p1",
            email="n_p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.doc_user = User.objects.create_user(
            username="n_d1",
            email="n_d1@example.com",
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
            medical_registration_number="REG-NOTIF-01",
            registration_council="MMC",
            years_of_experience=8,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )
        self.other_user = User.objects.create_user(
            username="n_other",
            email="n_other@example.com",
            password="StrongPassword123!",
            first_name="Other",
            last_name="User",
            role=User.Role.PATIENT,
            is_verified=True,
        )

        self.notif_list_url = reverse("notification-list")
        self.unread_url = reverse("notification-unread-count")
        self.read_all_url = reverse("notification-read-all")
        self.queue_url = reverse("doctor-consultation-queue")
        self.consultations_url = reverse("consultation-list-create")

    def _create_slot(self, hours_ahead=10):
        start = timezone.now() + timedelta(hours=hours_ahead)
        return DoctorAvailabilitySlot.objects.create(
            doctor=self.doc_profile,
            start_time=start,
            end_time=start + timedelta(hours=1),
            status=DoctorAvailabilitySlot.SlotStatus.OPEN,
        )

    def test_consultation_transitions_create_expected_notifications_and_queue_order(self):
        slot1 = self._create_slot(10)
        slot2 = self._create_slot(12)

        # Patient books slot1 and slot2 -> Doctor gets 2 CONSULTATION_REQUESTED notifications
        self.client.force_authenticate(user=self.patient)
        c1 = self.client.post(self.consultations_url, {"slot_id": str(slot1.id)}, format="json").data
        c2 = self.client.post(self.consultations_url, {"slot_id": str(slot2.id)}, format="json").data

        # Doctor queue is oldest first (c1 then c2)
        self.client.force_authenticate(user=self.doc_user)
        queue = self.client.get(self.queue_url).data
        self.assertEqual([q["id"] for q in queue], [c1["id"], c2["id"]])

        self.assertEqual(self.client.get(self.unread_url).data["unread_count"], 2)

        # Doctor accepts c1 -> Patient gets CONSULTATION_ACCEPTED
        self.client.post(reverse("consultation-accept", args=[c1["id"]]), format="json")
        # Doctor declines c2 -> Patient gets CONSULTATION_DECLINED
        self.client.post(reverse("consultation-decline", args=[c2["id"]]), format="json")

        # Patient cancels c1 -> Doctor gets CONSULTATION_CANCELLED
        self.client.force_authenticate(user=self.patient)
        patient_notifs = self.client.get(self.notif_list_url).data
        self.assertEqual(len(patient_notifs), 2)
        self.assertEqual(
            {n["notification_type"] for n in patient_notifs},
            {"CONSULTATION_ACCEPTED", "CONSULTATION_DECLINED"},
        )
        self.client.post(reverse("consultation-cancel", args=[c1["id"]]))

        self.client.force_authenticate(user=self.doc_user)
        doc_notifs = self.client.get(self.notif_list_url).data
        self.assertEqual(len(doc_notifs), 3)
        self.assertEqual(doc_notifs[0]["notification_type"], "CONSULTATION_CANCELLED")

    def test_failed_transition_does_not_create_notification(self):
        slot = self._create_slot(10)
        self.client.force_authenticate(user=self.patient)
        c = self.client.post(self.consultations_url, {"slot_id": str(slot.id)}, format="json").data

        # Doctor cannot complete a PENDING consultation
        self.client.force_authenticate(user=self.doc_user)
        res = self.client.post(reverse("consultation-complete", args=[c["id"]]))
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Notification.objects.filter(recipient=self.patient).count(), 0)

    def test_notification_isolation_and_read_endpoints(self):
        n1 = Notification.objects.create(
            recipient=self.patient,
            notification_type=Notification.NotificationType.CONSULTATION_ACCEPTED,
            title="Accepted",
            message="Your request was accepted.",
        )
        Notification.objects.create(
            recipient=self.patient,
            notification_type=Notification.NotificationType.CONSULTATION_COMPLETED,
            title="Completed",
            message="Your consultation is complete.",
        )

        # Other user cannot see or mark patient's notification read
        self.client.force_authenticate(user=self.other_user)
        self.assertEqual(len(self.client.get(self.notif_list_url).data), 0)
        self.assertEqual(
            self.client.post(reverse("notification-mark-read", args=[n1.id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Patient marks one read, then marks all read
        self.client.force_authenticate(user=self.patient)
        self.assertEqual(self.client.get(self.unread_url).data["unread_count"], 2)
        self.assertEqual(
            self.client.post(reverse("notification-mark-read", args=[n1.id])).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(self.client.get(self.unread_url).data["unread_count"], 1)
        self.client.post(self.read_all_url)
        self.assertEqual(self.client.get(self.unread_url).data["unread_count"], 0)


@override_settings(CHANNEL_LAYERS=TEST_CHANNEL_LAYERS)
class WebSocketNotificationTests(TransactionTestCase):
    """WebSocket ticket authentication, private group isolation, and event delivery tests."""

    def setUp(self):
        self.user1 = User.objects.create_user(
            username="ws_u1",
            email="ws_u1@example.com",
            password="StrongPassword123!",
            first_name="User",
            last_name="One",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.user2 = User.objects.create_user(
            username="ws_u2",
            email="ws_u2@example.com",
            password="StrongPassword123!",
            first_name="User",
            last_name="Two",
            role=User.Role.DOCTOR,
            is_verified=True,
        )

    def test_unauthenticated_and_expired_ticket_rejected(self):
        async def run():
            comm_no_auth = WebsocketCommunicator(application, "/ws/notifications/")
            connected, _ = await comm_no_auth.connect()
            self.assertFalse(connected)

            expired = await WebSocketTicket.objects.acreate(
                user=self.user1,
                expires_at=timezone.now() - timedelta(seconds=10),
            )
            comm_expired = WebsocketCommunicator(
                application, f"/ws/notifications/?ticket={expired.token}"
            )
            connected_exp, _ = await comm_expired.connect()
            self.assertFalse(connected_exp)

        async_to_sync(run)()

    def test_authenticated_private_group_delivery_and_command_rejection(self):
        async def run():
            t1 = await WebSocketTicket.objects.acreate(
                user=self.user1,
                expires_at=timezone.now() + timedelta(seconds=60),
            )
            t2 = await WebSocketTicket.objects.acreate(
                user=self.user2,
                expires_at=timezone.now() + timedelta(seconds=60),
            )

            c1 = WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={t1.token}",
                headers=[(b"origin", b"http://localhost")],
            )
            c2 = WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={t2.token}",
                headers=[(b"origin", b"http://localhost")],
            )
            ok1, _ = await c1.connect()
            ok2, _ = await c2.connect()
            self.assertTrue(ok1)
            self.assertTrue(ok2)

            # Re-using single-use ticket fails
            c1_reuse = WebsocketCommunicator(
                application,
                f"/ws/notifications/?ticket={t1.token}",
                headers=[(b"origin", b"http://localhost")],
            )
            ok_reuse, _ = await c1_reuse.connect()
            self.assertFalse(ok_reuse)

            # Client cannot trigger consultation or arbitrary notification events
            await c1.send_json_to({"type": "accept_consultation", "id": "123"})
            err_resp = await c1.receive_json_from()
            self.assertIn("error", err_resp)

            # Event sent to user2's private group is received ONLY by user2
            channel_layer = get_channel_layer()
            await channel_layer.group_send(
                f"user_notifications_{self.user2.id}",
                {
                    "type": "notification_event",
                    "payload": {
                        "event": "notification",
                        "title": "New Consultation Request",
                    },
                },
            )
            msg2 = await c2.receive_json_from()
            self.assertEqual(msg2["title"], "New Consultation Request")
            self.assertTrue(await c1.receive_nothing())

            await c1.disconnect()
            await c2.disconnect()

        async_to_sync(run)()
