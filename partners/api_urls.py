from django.urls import path
from . import views
from .integration_api import PartnerMeStatusView
from .public_api import PartnerPublicDetailView
from .suspension_api import PartnerReportCreateView

app_name = 'partners_api'

urlpatterns = [
    path('', views.PartnerListCreateView.as_view(), name='partner-list-create'),
    # Status partner yang login, untuk guard.js di halaman M4 (T24). Harus di atas rute detail.
    path('me/status', PartnerMeStatusView.as_view(), name='partner-me-status'),
    path('me/status/', PartnerMeStatusView.as_view()),
    path('<int:pk>/', PartnerPublicDetailView.as_view(), name='partner-detail'),
    # Laporan pembeli dari halaman lapor M3, dibuka lewat link footer M5 (T23)
    path('<int:pk>/reports', PartnerReportCreateView.as_view(), name='partner-reports'),
    path('<int:pk>/reports/', PartnerReportCreateView.as_view()),
    # Kode PRT tidak lagi dipakai (T37): selain id angka selalu 404 NOT_FOUND.
    path('<str:identifier>/', PartnerPublicDetailView.as_view(), name='partner-detail-by-partner-id'),
]
