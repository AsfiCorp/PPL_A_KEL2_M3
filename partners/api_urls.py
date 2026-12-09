from django.urls import path
from . import views
from .public_api import PartnerPublicDetailView

app_name = 'partners_api'

urlpatterns = [
    path('', views.PartnerListCreateView.as_view(), name='partner-list-create'),
    path('<int:pk>/', PartnerPublicDetailView.as_view(), name='partner-detail'),
    # Kode PRT tidak lagi dipakai (T37): selain id angka selalu 404 NOT_FOUND.
    path('<str:identifier>/', PartnerPublicDetailView.as_view(), name='partner-detail-by-partner-id'),
]
