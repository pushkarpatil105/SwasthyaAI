"""URL routing for patient health records and attachments."""

from django.urls import path

from .views import (
    HealthRecordAttachmentDeleteView,
    HealthRecordAttachmentDownloadView,
    HealthRecordAttachmentUploadView,
    HealthRecordDetailView,
    HealthRecordListCreateView,
)

urlpatterns = [
    path("", HealthRecordListCreateView.as_view(), name="health-record-list-create"),
    path("<uuid:record_id>/", HealthRecordDetailView.as_view(), name="health-record-detail"),
    path(
        "<uuid:record_id>/attachments/",
        HealthRecordAttachmentUploadView.as_view(),
        name="health-record-attachment-upload",
    ),
    path(
        "attachments/<uuid:attachment_id>/download/",
        HealthRecordAttachmentDownloadView.as_view(),
        name="health-record-attachment-download",
    ),
    path(
        "attachments/<uuid:attachment_id>/",
        HealthRecordAttachmentDeleteView.as_view(),
        name="health-record-attachment-delete",
    ),
]
