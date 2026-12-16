"""Root URL configuration for the AI Healthcare Platform."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/profiles/", include("profiles.urls")),
    path("api/screening/", include("screening.urls")),
    path("api/health-records/", include("health_records.urls")),
    path("api/consultations/", include("consultations.urls")),
    path("api/notifications/", include("notifications.urls")),
]
