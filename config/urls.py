"""
URL configuration for config project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from partners.views import PartnerListCreateView, api_docs, openapi_yaml
from partners.public_api import PartnerPublicDetailView, RegistrationStatusView, UnitUsahaListView
from partners.integration_api import DashboardSummaryView, EventRetryView
from partners.suspension_api import AppealCreateView, AppealFormView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Antarmuka Pengguna (UI)
    path('', include('partners.ui_urls')),
    # Standar Panduan API Bersama (Modul M3 v1)
    path('api/m3/v1/partners/', include('partners.api_urls', namespace='partners_api')),
    # Tanpa garis miring akhir juga diterima, sesuai pemanggilan M5 (T37)
    path('api/m3/v1/partners', PartnerListCreateView.as_view()),
    path('api/m3/v1/partners/<int:pk>', PartnerPublicDetailView.as_view()),
    # Cek status pendaftaran pakai email usaha (M3-US3, T37)
    path('api/m3/v1/registrations', RegistrationStatusView.as_view(), name='registration-status-api'),
    path('api/m3/v1/registrations/', RegistrationStatusView.as_view()),
    path('api/m3/v1/unit-usaha', UnitUsahaListView.as_view(), name='unit-usaha-api'),
    path('api/m3/v1/unit-usaha/', UnitUsahaListView.as_view()),
    # K-03: jumlah partner per status untuk dashboard M2 (T24)
    path('api/m3/v1/dashboard-summary', DashboardSummaryView.as_view(), name='dashboard-summary-api'),
    path('api/m3/v1/dashboard-summary/', DashboardSummaryView.as_view()),
    path('api/m3/v1/internal/events/retry', EventRetryView.as_view(), name='event-retry-api'),
    path('api/m3/v1/internal/events/retry/', EventRetryView.as_view()),
    # Banding partner yang ditangguhkan (M3-US4, T23)
    path('api/m3/v1/appeals/form', AppealFormView.as_view(), name='appeal-form-api'),
    path('api/m3/v1/appeals/form/', AppealFormView.as_view()),
    path('api/m3/v1/appeals', AppealCreateView.as_view(), name='appeal-create-api'),
    path('api/m3/v1/appeals/', AppealCreateView.as_view()),
    path('api/m3/v1/docs/', api_docs, name='api-docs'),
    path('api/m3/v1/openapi.yaml', openapi_yaml, name='openapi-yaml'),
    # API admin M3: verifikasi pendaftaran (T22)
    path('api/m3/v1/admin/', include('partners.admin_urls', namespace='partners_admin_api')),
    # Kompatibilitas mundur endpoint sebelumnya
    path('api/partners/', include('partners.urls', namespace='partners')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
