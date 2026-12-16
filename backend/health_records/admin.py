from django.contrib import admin

from .models import HealthRecord, HealthRecordAttachment


class HealthRecordAttachmentInline(admin.TabularInline):
    model = HealthRecordAttachment
    extra = 0
    readonly_fields = ("original_filename", "content_type", "file_size", "uploaded_at")
    exclude = ("file",)


@admin.register(HealthRecord)
class HealthRecordAdmin(admin.ModelAdmin):
    list_display = ("title", "patient", "record_type", "record_date", "created_at")
    list_filter = ("record_type", "record_date")
    search_fields = ("title", "healthcare_provider", "patient__email")
    inlines = (HealthRecordAttachmentInline,)
