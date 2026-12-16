"""URL routing for patient profiles, doctor profiles, documents, and admin verification."""

from django.urls import path

from .views import (
    AdminAllDoctorsView,
    AdminApproveDoctorView,
    AdminDoctorDetailView,
    AdminDoctorDocumentDownloadView,
    AdminOverviewStatsView,
    AdminPatientsListView,
    AdminPendingDoctorsView,
    AdminRejectDoctorView,
    AdminReviewedDoctorsView,
    AdminVerificationAuditListView,
    DoctorDocumentDeleteView,
    DoctorDocumentDownloadView,
    DoctorDocumentListCreateView,
    DoctorProfileView,
    PatientProfileView,
)

urlpatterns = [
    path("patient/", PatientProfileView.as_view(), name="patient-profile"),
    path("doctor/", DoctorProfileView.as_view(), name="doctor-profile"),
    path("doctor/documents/", DoctorDocumentListCreateView.as_view(), name="doctor-documents"),
    path("doctor/documents/<int:doc_id>/", DoctorDocumentDeleteView.as_view(), name="doctor-document-delete"),
    path(
        "doctor/documents/<int:doc_id>/download/",
        DoctorDocumentDownloadView.as_view(),
        name="doctor-document-download",
    ),
    path("admin/overview/", AdminOverviewStatsView.as_view(), name="admin-overview"),
    path("admin/doctors/", AdminAllDoctorsView.as_view(), name="admin-doctors-all"),
    path("admin/doctors/pending/", AdminPendingDoctorsView.as_view(), name="admin-doctors-pending"),
    path("admin/doctors/reviewed/", AdminReviewedDoctorsView.as_view(), name="admin-doctors-reviewed"),
    path("admin/doctors/<int:doctor_id>/", AdminDoctorDetailView.as_view(), name="admin-doctor-detail"),
    path(
        "admin/doctors/<int:doctor_id>/documents/<int:doc_id>/download/",
        AdminDoctorDocumentDownloadView.as_view(),
        name="admin-doctor-document-download",
    ),
    path("admin/doctors/<int:doctor_id>/approve/", AdminApproveDoctorView.as_view(), name="admin-doctor-approve"),
    path("admin/doctors/<int:doctor_id>/reject/", AdminRejectDoctorView.as_view(), name="admin-doctor-reject"),
    path("admin/patients/", AdminPatientsListView.as_view(), name="admin-patients-list"),
    path("admin/audits/", AdminVerificationAuditListView.as_view(), name="admin-audits-list"),
]
