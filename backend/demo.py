"""Disposable localhost-only demo with fictional users. Run with python backend/demo.py."""
from datetime import timedelta
import os
import secrets


def main():
    os.environ.update(
        DJANGO_SETTINGS_MODULE="config.demo_settings",
        DJANGO_SECRET_KEY=secrets.token_urlsafe(48),
        DJANGO_DEBUG="True",
        DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1",
        WEBRTC_TURN_URLS="", WEBRTC_STUN_URLS="",
    )
    import django
    django.setup()
    from django.conf import settings
    from django.core.management import call_command
    from django.utils import timezone
    from accounts.models import User
    from profiles.models import DoctorProfile
    from consultations.models import Consultation, DoctorAvailabilitySlot
    from health_records.models import HealthRecord, HealthRecordAttachment
    from screening.models import Measurement, FollowUp
    from django.core.files.base import ContentFile
    from PIL import Image, ImageDraw, ImageFont
    from io import BytesIO

    if settings.DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
        raise RuntimeError("Only an isolated temporary database is allowed.")
    call_command("migrate", interactive=False, verbosity=0)
    password = secrets.token_urlsafe(14)

    def account(name, role, verified=True):
        return User.objects.create_user(
            username=name, email=f"{name}@example.test", first_name=name.title(), last_name="Demo",
            role=role, password=password, is_verified=verified,
        )

    patient = account("patient", "PATIENT")
    account("admin", "ADMIN")
    now = timezone.now()
    report = HealthRecord.objects.create(patient=patient, record_date=now.date(), title="Sample lab report",
                                         record_type="LAB_REPORT", description="Fictional demonstration record")
    image = Image.new("RGB", (1300, 540), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("arial.ttf", 46)
    except OSError:
        font = ImageFont.load_default(size=46)
    for index, line in enumerate(["Fictional sample", "Haemoglobin     10.5 g/dL    12.0 - 16.0",
                                  "Glucose      128 mg/dL    70 - 100", "Platelets   182000 /uL    150000 - 400000"]):
        draw.text((50, 40 + index * 110), line, font=font, fill="black")
    stream = BytesIO()
    image.save(stream, "PNG")
    HealthRecordAttachment.objects.create(
        health_record=report, file=ContentFile(stream.getvalue(), name="sample.png"),
        original_filename="sample.png", content_type="image/png", file_size=stream.tell())
    for i, (bp, glucose, weight) in enumerate([(124,110,69), (122,102,68.9), (119,108,68.4),
                                                (123,105,68.5), (118,96,68.3), (120,98,68.2)]):
        Measurement.objects.create(patient=patient, measured_at=now-timedelta(days=7*(5-i)),
                                   systolic=bp, diastolic=bp-42+i%3, glucose=glucose,
                                   weight=weight, height=174, a1c=5.4 if i==5 else None, egfr=94 if i==5 else None)
    FollowUp.objects.create(patient=patient, title="Review sample report", due=now.date())
    for index, (name, specialty) in enumerate([
        ("doctor", "General Medicine"), ("second", "Dermatology"), ("pending", "Pediatrics")
    ]):
        approved = name != "pending"
        doctor = DoctorProfile.objects.create(
            user=account(name, "DOCTOR", approved),
            full_name=["Dr. Asha Demo", "Dr. Ravi Demo", "Dr. Neha Demo"][index],
            specialization=specialty, qualification="MBBS", phone_number="0000000000",
            medical_registration_number=f"DEMO-{index}", registration_council="Demo",
            years_of_experience=5, verification_status="APPROVED" if approved else "PENDING",
            professional_bio="Fictional profile for testing only.",
        )
        if approved:
            for hours in (0, 2, 24):
                start = now + timedelta(hours=hours, minutes=10 + index)
                DoctorAvailabilitySlot.objects.create(doctor=doctor, start_time=start,
                                                       end_time=start + timedelta(minutes=30))
        if name == "doctor":
            past = DoctorAvailabilitySlot.objects.create(
                doctor=doctor, start_time=now - timedelta(hours=2),
                end_time=now - timedelta(hours=1), status="BOOKED",
            )
            Consultation.objects.create(patient=patient, doctor=doctor, slot=past,
                                        status="ACCEPTED", reason="Demo follow-up")
    print("Local demo only. Use fictitious data. Everything resets on exit.")
    print("patient@example.test | doctor@example.test | admin@example.test")
    print("Temporary password:", password, flush=True)
    port = int(os.getenv("DEMO_PORT", "8001"))
    call_command("runserver", f"127.0.0.1:{port}", use_reloader=False)


if __name__ == "__main__":
    main()
