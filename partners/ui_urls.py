from django.urls import path
from django.contrib.auth.views import LogoutView
from . import admin_auth, admin_ui
from . import views

app_name = 'partner_ui'

urlpatterns = [
    path('', views.home, name='home'),
    path('keluar/', LogoutView.as_view(next_page='partner_ui:home'), name='logout'),
    path('admin-login/', admin_auth.admin_login, name='admin-login'),
    path('admin-login/m1/', admin_auth.admin_login_m1, name='admin-login-m1'),
    path('admin-logout/', admin_auth.admin_logout, name='admin-logout'),
    path('toko-saya/', views.my_store, name='my-store'),
    path('pendaftaran-partner/', views.register_partner, name='partner-registration'),
    path('pendaftaran-partner/status/', views.registration_status, name='registration-status'),
    path('pendaftaran-partner/cek-langkah/', views.check_step, name='check-step'),
    path('admin-dashboard/', admin_ui.admin_dashboard, name='admin-dashboard'),
    path('verifikasi-partner/', admin_ui.partner_verification_list, name='partner-verification-list'),
    path('verifikasi-partner/<int:pk>/', admin_ui.partner_verification_detail, name='partner-verification-detail'),
    path('verifikasi-partner/<int:pk>/setujui/', admin_ui.approve_partner, name='partner-verification-approve'),
    path('verifikasi-partner/<int:pk>/tolak/', admin_ui.reject_partner, name='partner-verification-reject'),
    path('verifikasi-partner/<int:pk>/akun-m1/', admin_ui.retry_m1_account, name='partner-m1-account'),
    path('kelola-partner/', admin_ui.partner_management_list, name='partner-management-list'),
    path('kelola-partner/<int:pk>/', admin_ui.managed_partner_detail, name='managed-partner-detail'),
    path('kelola-partner/<int:pk>/tangguhkan/', admin_ui.suspend_partner, name='partner-suspend'),
    path('kelola-partner/<int:pk>/aktifkan/', admin_ui.reactivate_partner, name='partner-reactivate'),
    path('kelola-partner/<int:pk>/kirim-ulang-email/', admin_ui.resend_suspension_email, name='partner-resend-email'),
    path('kelola-partner/<int:pk>/abaikan-laporan/', admin_ui.ignore_reports, name='partner-ignore-reports'),
    path('kelola-partner/banding/<int:pk>/tolak/', admin_ui.reject_appeal, name='appeal-reject'),
]
