"""Rute API admin M3 (T22). Dipasang di /api/m3/v1/admin/.

Setiap rute diterima dengan dan tanpa garis miring akhir.
"""
from django.urls import path

from .admin_api import (
    AdminPartnerApproveView,
    AdminPartnerListView,
    AdminPartnerM1AccountView,
    AdminPartnerRejectView,
)

app_name = "partners_admin_api"

urlpatterns = [
    path("partners", AdminPartnerListView.as_view(), name="admin-partner-list"),
    path("partners/", AdminPartnerListView.as_view()),
    path("partners/<int:pk>/approve", AdminPartnerApproveView.as_view(), name="admin-partner-approve"),
    path("partners/<int:pk>/approve/", AdminPartnerApproveView.as_view()),
    path("partners/<int:pk>/reject", AdminPartnerRejectView.as_view(), name="admin-partner-reject"),
    path("partners/<int:pk>/reject/", AdminPartnerRejectView.as_view()),
    path("partners/<int:pk>/m1-account", AdminPartnerM1AccountView.as_view(), name="admin-partner-m1-account"),
    path("partners/<int:pk>/m1-account/", AdminPartnerM1AccountView.as_view()),
]
