"""URL routing for availability, doctor discovery, and consultations."""

from django.urls import path

from .views import (
    AdminConsultationListView,
    ConsultationAcceptView,
    ConsultationCallConfigView,
    ConsultationCallSessionsView,
    ConsultationCallStartView,
    ConsultationCallTransitionView,
    ConsultationCancelView,
    ConsultationCompleteView,
    ConsultationDeclineView,
    ConsultationDetailView,
    ConsultationListCreateView,
    DoctorAvailabilityDetailView,
    DoctorAvailabilityListCreateView,
    DoctorConsultationQueueView,
    DoctorDiscoveryDetailView,
    DoctorDiscoveryListView,
    DoctorDiscoverySlotsView,
)

urlpatterns = [
    path("availability/", DoctorAvailabilityListCreateView.as_view(), name="doctor-availability-list-create"),
    path("availability/<uuid:slot_id>/", DoctorAvailabilityDetailView.as_view(), name="doctor-availability-detail"),
    path("doctors/", DoctorDiscoveryListView.as_view(), name="doctor-discovery-list"),
    path("doctors/<int:doctor_id>/", DoctorDiscoveryDetailView.as_view(), name="doctor-discovery-detail"),
    path("doctors/<int:doctor_id>/slots/", DoctorDiscoverySlotsView.as_view(), name="doctor-discovery-slots"),
    path("queue/", DoctorConsultationQueueView.as_view(), name="doctor-consultation-queue"),
    path("admin/list/", AdminConsultationListView.as_view(), name="admin-consultation-list"),
    path("", ConsultationListCreateView.as_view(), name="consultation-list-create"),
    path("<uuid:consultation_id>/", ConsultationDetailView.as_view(), name="consultation-detail"),
    path("<uuid:consultation_id>/accept/", ConsultationAcceptView.as_view(), name="consultation-accept"),
    path("<uuid:consultation_id>/decline/", ConsultationDeclineView.as_view(), name="consultation-decline"),
    path("<uuid:consultation_id>/cancel/", ConsultationCancelView.as_view(), name="consultation-cancel"),
    path("<uuid:consultation_id>/complete/", ConsultationCompleteView.as_view(), name="consultation-complete"),
    path("<uuid:consultation_id>/call/config/", ConsultationCallConfigView.as_view(), name="consultation-call-config"),
    path("<uuid:consultation_id>/call/sessions/", ConsultationCallSessionsView.as_view(), name="consultation-call-sessions"),
    path("<uuid:consultation_id>/call/start/", ConsultationCallStartView.as_view(), name="consultation-call-start"),
    path(
        "<uuid:consultation_id>/call/<uuid:session_id>/transition/",
        ConsultationCallTransitionView.as_view(),
        name="consultation-call-transition",
    ),
]
