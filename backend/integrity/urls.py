from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
router = DefaultRouter()
router.register("paths", views.MonitoredPathViewSet, basename="path")
router.register("baseline", views.BaselineViewSet, basename="baseline")
router.register("events", views.EventViewSet, basename="event")
router.register("alerts", views.AlertViewSet, basename="alert")
urlpatterns = [
    path("auth/login/", views.LoginView.as_view()),
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/password-reset/", views.PasswordResetRequestView.as_view()),
    path("auth/password-reset/confirm/", views.PasswordResetConfirmView.as_view()),
    path("auth/logout/", views.LogoutView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("dashboard/", views.DashboardView.as_view()),
    path("reports/", views.ReportView.as_view()),
    path("monitor/config/", views.MonitorConfigView.as_view()),
    path("monitor/baseline/", views.MonitorBaselineView.as_view()),
    path("monitor/events/", views.MonitorIngestView.as_view()),
    path("", include(router.urls)),
]
