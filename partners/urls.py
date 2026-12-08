from django.urls import path
from . import views
from .public_api import PartnerPublicDetailView

app_name = 'partners'

urlpatterns = [
    path('', views.home, name='home'),
    path('toko-saya/', views.my_store, name='my-store'),
    path('pendaftaran-partner/', views.register_partner, name='partner-registration'),
    path('pendaftaran-partner/status/', views.registration_status, name='registration-status'),
    path('register/', views.PartnerRegistrationView.as_view(), name='partner-register'),
    path('<int:pk>/', PartnerPublicDetailView.as_view(), name='partner-detail'),
    path('<str:identifier>/', PartnerPublicDetailView.as_view(), name='partner-detail-by-partner-id'),
]
