"""URL routes for the screening app."""

from django.urls import path
from . import tracking, reports

from .views import DengueHistoryView, DenguePredictView, SymptomCheckView

urlpatterns = [
    path("readings/", tracking.Readings.as_view()),
    path("readings/<int:pk>/", tracking.ReadingDetail.as_view()),
    path("reminders/", tracking.Reminders.as_view()),
    path("reminders/<int:pk>/", tracking.ReminderDetail.as_view()),
    path("analyse/", reports.AnalyseReport.as_view()),
    path("shares/", reports.Shares.as_view()),
    path("shares/<uuid:pk>/", reports.RevokeShare.as_view()),
    path("shares/<uuid:pk>/download/", reports.DownloadSharedReport.as_view()),
    path("checks/", SymptomCheckView.as_view(), name="symptom-checks"),
    path("dengue/predict/", DenguePredictView.as_view(), name="dengue-predict"),
    path("dengue/history/", DengueHistoryView.as_view(), name="dengue-history"),
]
