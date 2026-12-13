"""Rute API admin M3 (T22, T23). Dipasang di /api/m3/v1/admin/.

Setiap rute diterima dengan dan tanpa garis miring akhir.
"""
from django.urls import path

from .admin_api import (
    AdminAppealListView,
    AdminAppealRejectView,
    AdminPartnerActivateView,
    AdminPartnerApproveView,
    AdminPartnerEmailView,
    AdminPartnerListView,
    AdminPartnerM1AccountView,
    AdminPartnerRejectView,
    AdminPartnerReportRejectView,
    AdminPartnerSuspendView,
    AdminReportListView,
)

app_name = "partners_admin_api"


def both(route, view, name):
    """Rute dengan dan tanpa garis miring akhir."""
    return [path(route, view, name=name), path(f"{route}/", view)]


urlpatterns = [
    *both("partners", AdminPartnerListView.as_view(), "admin-partner-list"),
    *both("partners/<int:pk>/approve", AdminPartnerApproveView.as_view(), "admin-partner-approve"),
    *both("partners/<int:pk>/reject", AdminPartnerRejectView.as_view(), "admin-partner-reject"),
    *both("partners/<int:pk>/m1-account", AdminPartnerM1AccountView.as_view(), "admin-partner-m1-account"),
    *both("partners/<int:pk>/suspend", AdminPartnerSuspendView.as_view(), "admin-partner-suspend"),
    *both("partners/<int:pk>/activate", AdminPartnerActivateView.as_view(), "admin-partner-activate"),
    *both("partners/<int:pk>/emails", AdminPartnerEmailView.as_view(), "admin-partner-emails"),
    *both("partners/<int:pk>/reports/reject", AdminPartnerReportRejectView.as_view(), "admin-partner-reports-reject"),
    *both("appeals", AdminAppealListView.as_view(), "admin-appeal-list"),
    *both("appeals/<int:pk>/reject", AdminAppealRejectView.as_view(), "admin-appeal-reject"),
    *both("reports", AdminReportListView.as_view(), "admin-report-list"),
]
