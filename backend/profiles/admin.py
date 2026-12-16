"""Django Admin configuration for profiles and doctor verification."""

from django.contrib import admin, messages

from .models import (
    DoctorProfile,
    DoctorVerificationAudit,
    DoctorVerificationDocument,
    PatientProfile,
)
from .services import approve_doctor_profile


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "user", "gender", "phone_number", "updated_at")
    search_fields = ("full_name", "user__email", "phone_number")


class DoctorVerificationDocumentInline(admin.TabularInline):
    model = DoctorVerificationDocument
    extra = 0
    readonly_fields = ("document_type", "original_filename", "content_type", "file_size", "verification_status", "uploaded_at")
    exclude = ("file",)


class DoctorVerificationAuditInline(admin.TabularInline):
    model = DoctorVerificationAudit
    extra = 0
    readonly_fields = ("previous_status", "new_status", "reviewed_by", "reason", "created_at")


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = (
        "full_name",
        "user",
        "specialization",
        "medical_registration_number",
        "verification_status",
        "reviewed_at",
    )
    list_filter = ("verification_status", "specialization")
    search_fields = ("full_name", "user__email", "medical_registration_number")
    readonly_fields = ("reviewed_at", "reviewed_by", "created_at", "updated_at")
    inlines = (DoctorVerificationDocumentInline, DoctorVerificationAuditInline)
    actions = ("approve_selected_doctors",)

    @admin.action(description="Approve selected doctor profiles")
    def approve_selected_doctors(self, request, queryset):
        updated = 0
        for profile in queryset:
            approve_doctor_profile(
                profile.id,
                request.user,
                notes="Approved via Django Admin action.",
            )
            updated += 1
        self.message_user(request, f"Approved {updated} doctor profile(s).", messages.SUCCESS)
