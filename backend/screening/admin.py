from django.contrib import admin

from .models import DengueScreeningAssessment


@admin.register(DengueScreeningAssessment)
class DengueScreeningAssessmentAdmin(admin.ModelAdmin):
    list_display = ("id", "patient", "risk_level", "probability_percent", "model_identifier", "created_at")
    list_filter = ("risk_level", "model_identifier")
    readonly_fields = ("patient", "submitted_features", "prediction_label", "risk_level", "probability_percent", "model_identifier", "created_at")
