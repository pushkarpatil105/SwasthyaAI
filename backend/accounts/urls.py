"""URL routes for authentication and role checks."""

from django.urls import path

from .views import (
    AdminOnlyPingView,
    CookieTokenRefreshView,
    DoctorOnlyPingView,
    LoginView,
    LogoutView,
    MeView,
    PatientOnlyPingView,
    RegisterView,
    VerifiedDoctorOnlyPingView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="auth-register"),
    path("login/", LoginView.as_view(), name="auth-login"),
    path("token/refresh/", CookieTokenRefreshView.as_view(), name="auth-token-refresh"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", MeView.as_view(), name="auth-me"),
    path("role-check/patient/", PatientOnlyPingView.as_view(), name="role-check-patient"),
    path("role-check/doctor/", DoctorOnlyPingView.as_view(), name="role-check-doctor"),
    path("role-check/verified-doctor/", VerifiedDoctorOnlyPingView.as_view(), name="role-check-verified-doctor"),
    path("role-check/admin/", AdminOnlyPingView.as_view(), name="role-check-admin"),
]
