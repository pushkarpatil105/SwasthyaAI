"""Private screenings, measurements and patient-authorized document access."""

import uuid

from django.conf import settings
from django.db import models


class Measurement(models.Model):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    measured_at = models.DateTimeField()
    systolic = models.PositiveSmallIntegerField(null=True, blank=True)
    diastolic = models.PositiveSmallIntegerField(null=True, blank=True)
    glucose = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    height = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    a1c = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    egfr = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ("-measured_at", "-pk")


class FollowUp(models.Model):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    due = models.DateField()
    done = models.BooleanField(default=False)

    class Meta:
        ordering = ("done", "due", "pk")


class ReportShare(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    attachment = models.ForeignKey("health_records.HealthRecordAttachment", on_delete=models.CASCADE)
    visit = models.ForeignKey("consultations.Consultation", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("attachment", "visit"), name="unique_visit_file")]


class SymptomCheck(models.Model):
    patient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="symptom_checks")
    symptoms = models.JSONField()
    pattern = models.CharField(max_length=64, null=True)
    matches = models.JSONField(default=list)
    model_identifier = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")


class DengueScreeningAssessment(models.Model):
    """Immutable screening assessment record owned by a PATIENT user."""

    patient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dengue_assessments",
    )
    submitted_features = models.JSONField()
    prediction_label = models.CharField(max_length=120)
    risk_level = models.CharField(max_length=20)
    probability_percent = models.DecimalField(max_digits=5, decimal_places=1)
    model_identifier = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"DengueScreeningAssessment({self.id}, patient={self.patient_id}, {self.risk_level})"
