from django.contrib import admin

from .models import CallSession, Consultation, DoctorAvailabilitySlot


@admin.register(DoctorAvailabilitySlot)
class DoctorAvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = ("id", "doctor", "start_time", "end_time", "status")
    list_filter = ("status",)


@admin.register(Consultation)
class ConsultationAdmin(admin.ModelAdmin):
    list_display = ("id", "patient", "doctor", "status", "created_at")
    list_filter = ("status",)


@admin.register(CallSession)
class CallSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "consultation", "initiated_by", "status", "started_at", "ended_at")
    list_filter = ("status",)
