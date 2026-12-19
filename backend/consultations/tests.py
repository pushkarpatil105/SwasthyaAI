"""Tests for Phase 6: Doctor availability, discovery, booking workflow, and concurrency."""

import threading
from django.db import connections
from health_records.models import HealthRecord
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from consultations.models import Consultation, DoctorAvailabilitySlot
from profiles.models import DoctorProfile
from notifications.presence import record_presence
from django.core.cache import caches

User = get_user_model()


class ConsultationWorkflowTests(APITestCase):
    """Availability, discovery, booking, permissions, and status transition tests."""

    def test_recent_presence_only_for_approved_doctors(self):
        self.client.force_authenticate(self.patient1)
        with self.settings(CACHES={
            "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
            "presence": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                         "LOCATION": "test-presence"},
        }):
            caches["presence"].clear()
            record_presence(self.approved_doc_user)
            record_presence(self.pending_doc_user)
            data = self.client.get(self.doctors_url).data
            self.assertEqual({d["id"]: d["recently_online"] for d in data},
                             {self.approved_doc.pk: True, self.other_doc.pk: False})
            caches["presence"].clear()
            self.assertFalse(any(d["recently_online"] for d in self.client.get(self.doctors_url).data))

    def setUp(self):
        self.patient1 = User.objects.create_user(
            username="c_p1",
            email="c_p1@example.com",
            password="StrongPassword123!",
            first_name="Asha",
            last_name="Rao",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.patient2 = User.objects.create_user(
            username="c_p2",
            email="c_p2@example.com",
            password="StrongPassword123!",
            first_name="Ravi",
            last_name="Kumar",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        self.approved_doc_user = User.objects.create_user(
            username="c_d1",
            email="c_d1@example.com",
            password="StrongPassword123!",
            first_name="Vikram",
            last_name="Mehta",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        self.approved_doc = DoctorProfile.objects.create(
            user=self.approved_doc_user,
            full_name="Dr. Vikram Mehta",
            phone_number="+919811122233",
            specialization="General Medicine",
            qualification="MBBS, MD",
            medical_registration_number="REG-APP-01",
            registration_council="MMC",
            years_of_experience=8,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )

        self.other_doc_user = User.objects.create_user(
            username="c_d2",
            email="c_d2@example.com",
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
            medical_registration_number="REG-APP-02",
            registration_council="MMC",
            years_of_experience=4,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )

        self.pending_doc_user = User.objects.create_user(
            username="c_dpend",
            email="c_dpend@example.com",
            password="StrongPassword123!",
            first_name="Pending",
            last_name="Doc",
            role=User.Role.DOCTOR,
            is_verified=False,
        )
        self.pending_doc = DoctorProfile.objects.create(
            user=self.pending_doc_user,
            full_name="Dr. Pending",
            phone_number="+919811122255",
            specialization="Dermatology",
            qualification="MBBS",
            medical_registration_number="REG-PEND-01",
            registration_council="MMC",
            years_of_experience=2,
            verification_status=DoctorProfile.VerificationStatus.PENDING,
        )

        self.avail_url = reverse("doctor-availability-list-create")
        self.doctors_url = reverse("doctor-discovery-list")
        self.consultations_url = reverse("consultation-list-create")

    def _future_slot_payload(self, hours_ahead=24, duration_hours=1):
        start = timezone.now() + timedelta(hours=hours_ahead)
        end = start + timedelta(hours=duration_hours)
        return {"start_time": start.isoformat(), "end_time": end.isoformat()}

    def test_availability_permissions_and_validations(self):
        # Patient and pending doctor cannot create slots
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(
            self.client.post(self.avail_url, self._future_slot_payload(), format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.client.force_authenticate(user=self.pending_doc_user)
        self.assertEqual(
            self.client.post(self.avail_url, self._future_slot_payload(), format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Approved doctor creates valid slot
        self.client.force_authenticate(user=self.approved_doc_user)
        res = self.client.post(self.avail_url, self._future_slot_payload(24, 1), format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        slot_id = res.data["id"]

        # Past slot rejected
        self.assertEqual(
            self.client.post(self.avail_url, self._future_slot_payload(-5, 1), format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # End <= start rejected
        start = timezone.now() + timedelta(hours=40)
        self.assertEqual(
            self.client.post(
                self.avail_url,
                {"start_time": start.isoformat(), "end_time": (start - timedelta(minutes=10)).isoformat()},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Overlapping slot rejected
        self.assertEqual(
            self.client.post(self.avail_url, self._future_slot_payload(24, 2), format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Another doctor cannot edit/delete slot
        self.client.force_authenticate(user=self.other_doc_user)
        detail_url = reverse("doctor-availability-detail", args=[slot_id])
        self.assertEqual(self.client.patch(detail_url, {}, format="json").status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete(detail_url).status_code, status.HTTP_404_NOT_FOUND)

    def test_multiple_approved_doctors_identical_slots_and_isolation(self):
        payload = self._future_slot_payload(72, 1)

        # First approved doctor creates slot
        self.client.force_authenticate(user=self.approved_doc_user)
        d1_res = self.client.post(self.avail_url, payload, format="json")
        self.assertEqual(d1_res.status_code, status.HTTP_201_CREATED)

        # Second approved doctor creates slot at the exact same date & time
        self.client.force_authenticate(user=self.other_doc_user)
        d2_res = self.client.post(self.avail_url, payload, format="json")
        self.assertEqual(d2_res.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(d1_res.data["id"], d2_res.data["id"])

        # Each doctor sees only their own slots
        d2_list = self.client.get(self.avail_url).data
        self.assertEqual([s["id"] for s in d2_list], [d2_res.data["id"]])

        self.client.force_authenticate(user=self.approved_doc_user)
        d1_list = self.client.get(self.avail_url).data
        self.assertEqual([s["id"] for s in d1_list], [d1_res.data["id"]])

        # Same doctor still cannot create an overlapping slot
        self.assertEqual(self.client.post(self.avail_url, payload, format="json").status_code, status.HTTP_400_BAD_REQUEST)

        # Patient discovery returns both doctors and their respective slots
        self.client.force_authenticate(user=self.patient1)
        doc1_slots = self.client.get(reverse("doctor-discovery-slots", args=[self.approved_doc.id])).data
        doc2_slots = self.client.get(reverse("doctor-discovery-slots", args=[self.other_doc.id])).data
        self.assertEqual([s["id"] for s in doc1_slots], [d1_res.data["id"]])
        self.assertEqual([s["id"] for s in doc2_slots], [d2_res.data["id"]])

    def test_slot_edit_delete_and_lifecycle_rules(self):
        self.client.force_authenticate(user=self.approved_doc_user)
        slot = self.client.post(self.avail_url, self._future_slot_payload(30, 1), format="json").data
        detail_url = reverse("doctor-availability-detail", args=[slot["id"]])

        # Edit OPEN slot date/time successfully
        new_start = timezone.now() + timedelta(hours=32)
        new_end = new_start + timedelta(hours=1)
        patch_res = self.client.patch(
            detail_url,
            {"start_time": new_start.isoformat(), "end_time": new_end.isoformat()},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)

        # Past slot cannot be edited
        past_slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.approved_doc,
            start_time=timezone.now() - timedelta(hours=2),
            end_time=timezone.now() - timedelta(hours=1),
            status=DoctorAvailabilitySlot.SlotStatus.OPEN,
        )
        past_url = reverse("doctor-availability-detail", args=[past_slot.id])
        self.assertEqual(
            self.client.patch(past_url, {"start_time": new_start.isoformat()}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Delete unused OPEN slot -> 204 and removed from patient discovery
        del_res = self.client.delete(detail_url)
        self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)
        self.client.force_authenticate(user=self.patient1)
        slots_res = self.client.get(reverse("doctor-discovery-slots", args=[self.approved_doc.id]))
        self.assertNotIn(slot["id"], [s["id"] for s in slots_res.data])

        # Unused CANCELLED slot can be deleted
        self.client.force_authenticate(user=self.approved_doc_user)
        cancelled_slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.approved_doc,
            start_time=timezone.now() + timedelta(hours=35),
            end_time=timezone.now() + timedelta(hours=36),
            status=DoctorAvailabilitySlot.SlotStatus.CANCELLED,
        )
        self.assertEqual(
            self.client.delete(reverse("doctor-availability-detail", args=[cancelled_slot.id])).status_code,
            status.HTTP_204_NO_CONTENT,
        )

        # Slot with historical DECLINED consultation -> delete soft-deletes (archived=True, 200)
        hist_slot = self.client.post(self.avail_url, self._future_slot_payload(45, 1), format="json").data
        hist_url = reverse("doctor-availability-detail", args=[hist_slot["id"]])
        self.client.force_authenticate(user=self.patient1)
        c_res = self.client.post(self.consultations_url, {"slot_id": hist_slot["id"]}, format="json")
        self.assertEqual(c_res.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(user=self.approved_doc_user)
        self.client.post(reverse("consultation-decline", args=[c_res.data["id"]]), {}, format="json")
        arch_res = self.client.delete(hist_url)
        self.assertEqual(arch_res.status_code, status.HTTP_200_OK)
        self.assertTrue(arch_res.data["archived"])
        self.assertNotIn(hist_slot["id"], [s["id"] for s in self.client.get(self.avail_url).data])
        # Historical consultation remains intact
        c_obj = Consultation.objects.get(id=c_res.data["id"])
        self.assertEqual(c_obj.status, Consultation.ConsultationStatus.DECLINED)

    def test_delete_held_and_booked_slots_cancels_consultations_notifies_and_ends_calls(self):
        from consultations.models import CallSession
        from notifications.models import Notification

        # 1. HELD slot (pending consultation)
        self.client.force_authenticate(user=self.approved_doc_user)
        held_slot = self.client.post(self.avail_url, self._future_slot_payload(50, 1), format="json").data
        self.client.force_authenticate(user=self.patient1)
        pending_c = self.client.post(self.consultations_url, {"slot_id": held_slot["id"]}, format="json").data

        self.client.force_authenticate(user=self.approved_doc_user)
        del_held = self.client.delete(reverse("doctor-availability-detail", args=[held_slot["id"]]))
        self.assertEqual(del_held.status_code, status.HTTP_200_OK)
        self.assertEqual(del_held.data["cancelled_consultations"], 1)
        self.assertEqual(
            Consultation.objects.get(id=pending_c["id"]).status,
            Consultation.ConsultationStatus.CANCELLED,
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.patient1,
                notification_type=Notification.NotificationType.CONSULTATION_CANCELLED,
                related_consultation_id=pending_c["id"],
            ).exists()
        )

        # 2. BOOKED slot (accepted consultation + active CallSession)
        now = timezone.now()
        booked_slot = DoctorAvailabilitySlot.objects.create(
            doctor=self.approved_doc,
            start_time=now - timedelta(minutes=5),
            end_time=now + timedelta(minutes=25),
            status=DoctorAvailabilitySlot.SlotStatus.BOOKED,
        )
        accepted_c = Consultation.objects.create(
            patient=self.patient1,
            doctor=self.approved_doc,
            slot=booked_slot,
            status=Consultation.ConsultationStatus.ACCEPTED,
        )
        active_call = CallSession.objects.create(
            consultation=accepted_c,
            initiated_by=self.patient1,
            status=CallSession.CallStatus.CONNECTED,
        )

        self.client.force_authenticate(user=self.approved_doc_user)
        del_booked = self.client.delete(reverse("doctor-availability-detail", args=[booked_slot.id]))
        self.assertEqual(del_booked.status_code, status.HTTP_200_OK)
        self.assertEqual(del_booked.data["cancelled_consultations"], 1)

        accepted_c.refresh_from_db()
        active_call.refresh_from_db()
        booked_slot.refresh_from_db()
        self.assertEqual(accepted_c.status, Consultation.ConsultationStatus.CANCELLED)
        self.assertEqual(active_call.status, CallSession.CallStatus.ENDED)
        self.assertEqual(active_call.end_reason, "slot_deleted_by_doctor")
        self.assertTrue(booked_slot.is_deleted)

        # Patient can no longer access call config or see slot in discovery
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(
            self.client.get(reverse("consultation-call-config", args=[accepted_c.id])).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.patient1,
                notification_type=Notification.NotificationType.CONSULTATION_CANCELLED,
                related_consultation_id=accepted_c.id,
            ).exists()
        )

    def test_discovery_counts_distinct_completed_patients_per_doctor(self):
        self.client.force_authenticate(self.patient1)
        self.assertTrue(all(row["patients_seen"] == 0 for row in self.client.get(self.doctors_url).data))
        for i, (doctor, patient, state) in enumerate([
            (self.approved_doc, self.patient1, "COMPLETED"),
            (self.approved_doc, self.patient1, "COMPLETED"),
            (self.approved_doc, self.patient2, "COMPLETED"),
            (self.other_doc, self.patient2, "COMPLETED"),
            (self.other_doc, self.patient1, "ACCEPTED"),
            (self.other_doc, self.patient1, "PENDING"),
            (self.other_doc, self.patient1, "DECLINED"),
            (self.other_doc, self.patient1, "CANCELLED"),
        ]):
            start = timezone.now() - timedelta(days=i + 1)
            slot = DoctorAvailabilitySlot.objects.create(
                doctor=doctor, start_time=start, end_time=start + timedelta(minutes=30),
            )
            Consultation.objects.create(doctor=doctor, patient=patient, slot=slot, status=state)
        counts = {row["id"]: row["patients_seen"] for row in self.client.get(self.doctors_url).data}
        self.assertEqual(counts[self.approved_doc.id], 2)
        self.assertEqual(counts[self.other_doc.id], 1)
        url = reverse("doctor-discovery-detail", args=[self.approved_doc.id])
        detail = self.client.get(url).data
        self.assertEqual(detail["patients_seen"], 2)
        self.assertEqual(detail["completed_visits"], 3)

    def test_doctor_discovery_shows_only_approved_doctors(self):
        # Doctor cannot use patient discovery
        self.client.force_authenticate(user=self.approved_doc_user)
        self.assertEqual(self.client.get(self.doctors_url).status_code, status.HTTP_403_FORBIDDEN)

        # Patient sees only approved doctors, never pending
        self.client.force_authenticate(user=self.patient1)
        res = self.client.get(self.doctors_url)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        names = [d["full_name"] for d in res.data]
        self.assertIn("Dr. Vikram Mehta", names)
        self.assertNotIn("Dr. Pending", names)

        # Pending doctor slots endpoint returns 404
        pend_slots_url = reverse("doctor-discovery-slots", args=[self.pending_doc.id])
        self.assertEqual(self.client.get(pend_slots_url).status_code, status.HTTP_404_NOT_FOUND)

        # Approved doctor detail endpoint returns public profile without private fields
        detail_url = reverse("doctor-discovery-detail", args=[self.approved_doc.id])
        detail_res = self.client.get(detail_url)
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data["full_name"], "Dr. Vikram Mehta")
        self.assertEqual(detail_res.data["verification_status"], "APPROVED")
        self.assertNotIn("medical_registration_number", detail_res.data)
        self.assertNotIn("phone_number", detail_res.data)

        # Pending doctor detail endpoint returns 404
        pend_detail_url = reverse("doctor-discovery-detail", args=[self.pending_doc.id])
        self.assertEqual(self.client.get(pend_detail_url).status_code, status.HTTP_404_NOT_FOUND)

    def test_booking_accept_decline_cancel_and_complete_workflow(self):
        # Create slot
        self.client.force_authenticate(user=self.approved_doc_user)
        slot = self.client.post(self.avail_url, self._future_slot_payload(10, 1), format="json").data
        slot_id = slot["id"]
        slot_detail_url = reverse("doctor-availability-detail", args=[slot_id])

        # Patient 1 books slot -> PENDING consultation, slot HELD
        self.client.force_authenticate(user=self.patient1)
        book_res = self.client.post(
            self.consultations_url,
            {"slot_id": slot_id, "reason": "Fever and headache for 3 days"},
            format="json",
        )
        self.assertEqual(book_res.status_code, status.HTTP_201_CREATED)
        cid = book_res.data["id"]
        self.assertEqual(book_res.data["status"], "PENDING")

        # Patient 2 cannot book HELD slot
        self.client.force_authenticate(user=self.patient2)
        self.assertEqual(
            self.client.post(self.consultations_url, {"slot_id": slot_id}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Doctor cannot edit HELD slot (deletion is allowed and cancels the pending consultation)
        self.client.force_authenticate(user=self.approved_doc_user)
        self.assertEqual(self.client.patch(slot_detail_url, {}, format="json").status_code, status.HTTP_400_BAD_REQUEST)

        # Other doctor cannot accept or view
        accept_url = reverse("consultation-accept", args=[cid])
        c_detail_url = reverse("consultation-detail", args=[cid])
        self.client.force_authenticate(user=self.other_doc_user)
        self.assertEqual(self.client.get(c_detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post(accept_url).status_code, status.HTTP_404_NOT_FOUND)

        # Assigned doctor declines -> slot released back to OPEN
        decline_url = reverse("consultation-decline", args=[cid])
        self.client.force_authenticate(user=self.approved_doc_user)
        dec_res = self.client.post(decline_url, {"note": "Please book evening slot."}, format="json")
        self.assertEqual(dec_res.status_code, status.HTTP_200_OK)
        self.assertEqual(dec_res.data["status"], "DECLINED")
        self.assertEqual(DoctorAvailabilitySlot.objects.get(id=slot_id).status, "OPEN")

        # Patient 2 books the released OPEN slot and doctor accepts -> BOOKED
        self.client.force_authenticate(user=self.patient2)
        book2 = self.client.post(self.consultations_url, {"slot_id": slot_id}, format="json")
        self.assertEqual(book2.status_code, status.HTTP_201_CREATED)
        cid2 = book2.data["id"]

        self.client.force_authenticate(user=self.approved_doc_user)
        acc_res = self.client.post(reverse("consultation-accept", args=[cid2]), format="json")
        self.assertEqual(acc_res.status_code, status.HTTP_200_OK)
        self.assertEqual(DoctorAvailabilitySlot.objects.get(id=slot_id).status, "BOOKED")

        # Cannot complete before scheduled end_time
        complete_url = reverse("consultation-complete", args=[cid2])
        self.assertEqual(self.client.post(complete_url).status_code, status.HTTP_400_BAD_REQUEST)

        # Patient 1 cannot cancel Patient 2's consultation
        cancel_url = reverse("consultation-cancel", args=[cid2])
        self.client.force_authenticate(user=self.patient1)
        self.assertEqual(self.client.post(cancel_url).status_code, status.HTTP_404_NOT_FOUND)

        # Patient 2 cancels accepted future consultation -> slot released to OPEN
        self.client.force_authenticate(user=self.patient2)
        can_res = self.client.post(cancel_url)
        self.assertEqual(can_res.status_code, status.HTTP_200_OK)
        self.assertEqual(can_res.data["status"], "CANCELLED")
        self.assertEqual(DoctorAvailabilitySlot.objects.get(id=slot_id).status, "OPEN")

        # Simulate elapsed slot for completion test
        slot_obj = DoctorAvailabilitySlot.objects.get(id=slot_id)
        slot_obj.start_time = timezone.now() - timedelta(hours=2)
        slot_obj.end_time = timezone.now() - timedelta(hours=1)
        slot_obj.status = DoctorAvailabilitySlot.SlotStatus.BOOKED
        slot_obj.save()
        c_done = Consultation.objects.create(
            patient=self.patient1,
            doctor=self.approved_doc,
            slot=slot_obj,
            status=Consultation.ConsultationStatus.ACCEPTED,
        )
        self.client.force_authenticate(user=self.approved_doc_user)
        complete = reverse("consultation-complete", args=[c_done.id])
        summary = {"summary": "Fictional visit summary for review."}
        self.client.force_authenticate(self.other_doc_user)
        self.assertEqual(self.client.post(complete, summary).status_code, 404)
        self.client.force_authenticate(self.approved_doc_user)
        self.assertEqual(self.client.post(complete, {"summary": "x" * 4001}).status_code, 400)
        comp_res = self.client.post(complete, summary, format="json")
        self.assertEqual(comp_res.status_code, status.HTTP_200_OK)
        self.assertEqual(comp_res.data["status"], "COMPLETED")
        self.assertEqual(self.client.post(complete, summary).status_code, 400)
        record = HealthRecord.objects.get()
        self.assertEqual(record.patient, self.patient1)
        self.assertEqual(record.description, summary["summary"])
        self.assertEqual(record.healthcare_provider, self.approved_doc.full_name)


class ConcurrentBookingPostgreSQLTest(TransactionTestCase):
    """Verify row-level locking prevents double booking when two patients book concurrently."""

    def test_concurrent_booking_allows_only_one_patient(self):
        p1 = User.objects.create_user(
            username="conc_p1",
            email="conc_p1@example.com",
            password="StrongPassword123!",
            first_name="P1",
            last_name="Test",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        p2 = User.objects.create_user(
            username="conc_p2",
            email="conc_p2@example.com",
            password="StrongPassword123!",
            first_name="P2",
            last_name="Test",
            role=User.Role.PATIENT,
            is_verified=True,
        )
        doc_user = User.objects.create_user(
            username="conc_doc",
            email="conc_doc@example.com",
            password="StrongPassword123!",
            first_name="Doc",
            last_name="Test",
            role=User.Role.DOCTOR,
            is_verified=True,
        )
        doc = DoctorProfile.objects.create(
            user=doc_user,
            full_name="Dr. Concurrent",
            phone_number="+919800000001",
            specialization="General Medicine",
            qualification="MBBS",
            medical_registration_number="REG-CONC-01",
            registration_council="MMC",
            years_of_experience=5,
            verification_status=DoctorProfile.VerificationStatus.APPROVED,
        )
        slot = DoctorAvailabilitySlot.objects.create(
            doctor=doc,
            start_time=timezone.now() + timedelta(hours=5),
            end_time=timezone.now() + timedelta(hours=6),
            status=DoctorAvailabilitySlot.SlotStatus.OPEN,
        )

        url = reverse("consultation-list-create")
        barrier = threading.Barrier(2)
        results = []

        def book(user):
            client = APIClient()
            client.force_authenticate(user=user)
            barrier.wait()
            try:
                res = client.post(url, {"slot_id": str(slot.id), "reason": "Concurrent test"}, format="json")
                results.append(res.status_code)
            finally:
                connections.close_all()

        t1 = threading.Thread(target=book, args=(p1,))
        t2 = threading.Thread(target=book, args=(p2,))
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        self.assertEqual(sorted(results), [status.HTTP_201_CREATED, status.HTTP_400_BAD_REQUEST])
        self.assertEqual(Consultation.objects.filter(slot=slot).count(), 1)
