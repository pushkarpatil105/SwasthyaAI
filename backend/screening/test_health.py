from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
import json
from types import SimpleNamespace

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APITestCase
from PIL import Image, ImageDraw, ImageFont

from accounts.models import User
from consultations.models import Consultation, DoctorAvailabilitySlot
from health_records.models import HealthRecord, HealthRecordAttachment
from profiles.models import DoctorProfile
from .services.labs import parse_row
from .models import Measurement


class HealthTests(APITestCase):
    def setUp(self):
        self.patient = self.account("one")
        self.other = self.account("two")
        self.client.force_authenticate(self.patient)

    def account(self, name, role="PATIENT"):
        return User.objects.create_user(username=name, email=name+"@example.test", role=role, is_verified=True)

    def post(self, path, **data):
        return self.client.post("/api/screening/"+path+"/", data, format="json")

    def test_overlap_and_independent_modules(self):
        for symptoms, expected in [
            ("fever headache chills nausea", {"Malaria", "Dengue"}),
            ("burning frequency cough wheezing night_cough", {"Urinary tract infection", "Asthma"}),
            ("fever gradual_fever headache diarrhoea", {"Typhoid"}),
            ("cough prolonged_cough night_sweats", {"Tuberculosis"}),
            ("fever", set()),
        ]:
            result = self.post("checks", symptoms=symptoms.split(), warning_signs=False, save=True)
            self.assertEqual({m["name"] for m in result.data["matches"]}, expected)
            self.assertEqual(self.client.get("/api/screening/checks/").data[0]["matches"], result.data["matches"])
        self.assertEqual(self.post("checks", symptoms=["night_cough"], warning_signs=False).status_code, 400)

    @patch("screening.views.load_model", side_effect=OSError)
    def test_urinary_rules_run_independently(self, loader):
        result = self.post("checks", symptoms=["burning","frequency"], warning_signs=False)
        self.assertEqual(result.data["pattern"], "Urinary tract infection")
        loader.assert_not_called()

    def test_readings_and_reminders(self):
        now = timezone.now()
        for bad in [{}, {"systolic": 120}, {"diastolic": 100, "systolic": 90}, {"weight": -1}, {"glucose": "NaN"}]:
            self.assertEqual(self.post("readings", measured_at=now, **bad).status_code, 400)
        row = self.post("readings", weight=65, height=170, measured_at=now, patient=self.other.pk)
        self.assertEqual(row.data["bmi"], 22.5)
        self.assertEqual(Measurement.objects.get().patient, self.patient)
        reminder = self.post("reminders", title="Discuss results", due=now.date())
        base = "/api/screening/"
        url = base+"reminders/"+str(reminder.data["id"])+"/"
        self.assertTrue(self.client.patch(url, {"done": True}, format="json").data["done"])
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(base+"readings/").data, [])
        self.assertEqual(self.client.get(base+"reminders/").data, [])
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.delete(base+"readings/"+str(row.data["id"])+"/").status_code, 404)

    def test_parser(self):
        for text, flag in [("Hb 10.0 g/dL 12–16", "Below"), ("HbA1c 6.2 % 4-5.6", "Above"),
                           ("WBC 6.7 x10^9/L 4-11", "Within"), ("Creatinine 1.2 mg/dL", "No range"),
                           ("Platelets 150,000 /µL 150,000–400,000", "Within")]:
            self.assertEqual(parse_row(text)["flag"], flag)
        for text in ["Glucose 55 50-100", "Hb >10 g/dL", "Hb 10 g/dL 18-12",
                     "Hb 10 g/dL 12-16 11-17", "Glucose 5,6 mmol/L", "RBC 4 5"]:
            self.assertIsNone(parse_row(text))

    def test_real_scanned_pdf_worker(self):
        image = Image.new("RGB", (1180, 280), "white")
        draw = ImageDraw.Draw(image)
        draw.text((50,80), "Glucose     128 mg/dL     70 - 100", fill="black", font=ImageFont.load_default(size=48))
        stream = BytesIO()
        image.save(stream, "PDF")
        file = SimpleUploadedFile("sample.pdf", stream.getvalue(), content_type="application/pdf")
        response = self.client.post("/api/screening/analyse/", {"file": file})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([(row["name"], row["flag"], row["method"]) for row in response.data["rows"]],
                         [("Glucose", "Above", "OCR")])

    @patch("screening.reports.subprocess.run")
    def test_analyse_upload(self, run):
        run.return_value = SimpleNamespace(stdout=json.dumps({"pages": [["Private name\nHb 10 g/dL 12-16", "OCR"]]}))
        url = "/api/screening/analyse/"
        self.assertEqual(self.client.post(url, {"file": SimpleUploadedFile("bad.pdf", b"bad")}).status_code, 400)
        result = self.client.post(url, {"file": SimpleUploadedFile("test.pdf", b"%PDF-123")})
        self.assertEqual(result.data["rows"][0]["flag"], "Below")
        self.assertNotIn("Private name", str(result.data))
        self.assertEqual(HealthRecord.objects.count(), 0)

    def test_share_lifecycle(self):
        user = self.account("doc", "DOCTOR")
        doctor = DoctorProfile.objects.create(user=user, full_name="Test", verification_status="APPROVED",
                                             years_of_experience=3)
        now = timezone.now()
        slot = DoctorAvailabilitySlot.objects.create(doctor=doctor, start_time=now, end_time=now+timedelta(hours=1))
        visit = Consultation.objects.create(patient=self.patient, doctor=doctor, slot=slot)
        record = HealthRecord.objects.create(patient=self.patient, title="Test", record_type="LAB_REPORT", record_date=now.date())
        att = HealthRecordAttachment.objects.create(health_record=record, file=SimpleUploadedFile("test.pdf", b"%PDF-123"),
            original_filename="lab.pdf", file_size=8, content_type="application/pdf")
        data = dict(visit=str(visit.pk), attachment=str(att.pk))
        self.assertEqual(self.post("shares", **data).status_code, 404)
        visit.status = "ACCEPTED"
        visit.save()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.post("shares", **data).status_code, 404)
        self.assertEqual(self.post("analyse", attachment=str(att.pk)).status_code, 404)
        self.client.force_authenticate(self.patient)
        url = "/api/screening/shares/"
        for action in ("revoke", "complete"):
            share = url + str(self.post("shares", **data).data["id"]) + "/"
            download = share + "download/"
            self.client.force_authenticate(self.account("outsider"+action, "DOCTOR"))
            self.assertEqual(self.client.get(download).status_code, 404)
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(url).data[0]["name"], "lab.pdf")
            response = self.client.get(download)
            self.assertEqual(b"".join(response.streaming_content), b"%PDF-123")
            doctor.verification_status = "PENDING"
            doctor.save()
            self.assertEqual(self.client.get(download).status_code, 404)
            doctor.verification_status = "APPROVED"
            doctor.save()
            self.client.force_authenticate(self.patient)
            if action == "revoke":
                self.assertEqual(self.client.delete(share).status_code, 204)
            else:
                visit.status = "COMPLETED"
                visit.save()
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(download).status_code, 404)
            self.client.force_authenticate(self.patient)
