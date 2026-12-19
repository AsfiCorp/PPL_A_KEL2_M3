from django.urls import path
from django.contrib.auth.views import LogoutView
from .admin_auth import AdminLoginView
from . import admin_ui
from . import views

app_name = 'partner_ui'

urlpatterns = [
    path('', views.home, name='home'),
    path('keluar/', LogoutView.as_view(next_page='partner_ui:home'), name='logout'),
    path('admin-login/', AdminLoginView.as_view(), name='admin-login'),
    path(
        'admin-logout/',
        LogoutView.as_view(next_page='partner_ui:admin-login'),
        name='admin-logout',
    ),
    path('toko-saya/', views.my_store, name='my-store'),
    path('pendaftaran-partner/', views.register_partner, name='partner-registration'),
    path('pendaftaran-partner/status/', views.registration_status, name='registration-status'),
    path('admin-dashboard/', admin_ui.admin_dashboard, name='admin-dashboard'),
    path('verifikasi-partner/', admin_ui.partner_verification_list, name='partner-verification-list'),
    path('verifikasi-partner/<int:pk>/', admin_ui.partner_verification_detail, name='partner-verification-detail'),
    path('verifikasi-partner/<int:pk>/setujui/', admin_ui.approve_partner, name='partner-verification-approve'),
    path('verifikasi-partner/<int:pk>/tolak/', admin_ui.reject_partner, name='partner-verification-reject'),
    path('kelola-partner/', admin_ui.partner_management_list, name='partner-management-list'),
    path('kelola-partner/<int:pk>/', admin_ui.managed_partner_detail, name='managed-partner-detail'),
    path('kelola-partner/<int:pk>/ubah/', admin_ui.edit_partner, name='partner-edit'),
    path('kelola-partner/<int:pk>/tangguhkan/', admin_ui.suspend_partner, name='partner-suspend'),
    path('kelola-partner/<int:pk>/aktifkan/', admin_ui.reactivate_partner, name='partner-reactivate'),
]
