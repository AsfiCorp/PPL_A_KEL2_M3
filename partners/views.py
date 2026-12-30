from pathlib import Path
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from . import m2_client
from .forms import PartnerRegistrationForm
from .models import Partner
from .public_api import (
    MSG_EMAIL_REQUIRED,
    MSG_REGISTRATION_NOT_FOUND,
    catalog_list,
)
from .serializers import PartnerRegistrationSerializer
from . import validators
from .validators import email_format_message


def _registration_context(request, form, **extra):
    """Konteks halaman pendaftaran, termasuk pilihan unit usaha dari M2 (K-02)."""
    try:
        units = m2_client.list_unit_usaha()
        available = True
    except m2_client.M2Unavailable:
        units, available = [], False
    return {
        'active_page': 'my_store',
        'form': form,
        'unit_usaha_options': units,
        'unit_usaha_available': available,
        'selected_unit_usaha': request.POST.get('unit_usaha_id', ''),
        # BUG-003 QA: batas tanggal lahir di sisi browser (usia minimal 17 tahun,
        # tidak boleh masa depan). Validasi server tetap di validators.py.
        'tanggal_lahir_min': _batas_usia_minimal(),
        'tanggal_lahir_max': timezone.localdate(),
        **extra,
    }


def _batas_usia_minimal():
    hari_ini = timezone.localdate()
    usia_minimal = getattr(validators, 'USIA_MINIMAL', 17)
    try:
        return hari_ini.replace(year=hari_ini.year - usia_minimal)
    except ValueError:  # 29 Februari
        return hari_ini.replace(year=hari_ini.year - usia_minimal, day=28)


def _pending_email_notice(request):
    """BUG-005 QA: email yang didaftarkan sudah punya pendaftaran pending.

    Beri tahu pengguna dan tautkan ke cek status, supaya alur tetap jalan
    walau pendaftaran dilakukan dari perangkat lain (session berbeda).
    """
    from urllib.parse import urlencode

    for field, value in (
        ('email_usaha', request.POST.get('email_usaha')),
        ('email_akun', request.POST.get('account_email')),
    ):
        email = (value or '').strip()
        if not email:
            continue
        partner = (
            Partner.objects.filter(**{f'{field}__iexact': email})
            .order_by('-created_at').first()
        )
        if partner is not None and partner.status == Partner.StatusPendaftaran.PENDING:
            return {
                'email': email,
                'url': reverse('partner_ui:registration-status') + '?' + urlencode({'email': email}),
            }
    return None


def home(request):
    return render(request, 'partners/home.html', {'active_page': 'home'})


def my_store(request):
    if request.user.is_authenticated:
        partners = Partner.objects.filter(user=request.user)
    else:
        application_id = request.session.get('partner_application_id')
        partners = Partner.objects.filter(pk=application_id) if application_id else Partner.objects.none()

    if partners.exists():
        partner = partners.first()
        return render(
            request,
            'partners/registration_status.html',
            {
                'active_page': 'my_store',
                'partner': partner,
                'submitted_at': timezone.localtime(partner.created_at) if partner.created_at else None,
            },
        )

    form = PartnerRegistrationForm()
    return render(request, 'partners/register_partner.html', _registration_context(request, form))


@never_cache
def register_partner(request):
    application_id = request.session.get('partner_application_id')
    if application_id and Partner.objects.filter(
        pk=application_id,
        status=Partner.StatusPendaftaran.PENDING,
    ).exists():
        return redirect('partner_ui:registration-status')

    if request.method == 'POST':
        if request.POST.get('complete_registration') == 'true':
            registration_data = request.POST.copy()
            registration_data.update(request.FILES)
            serializer = PartnerRegistrationSerializer(
                data=registration_data,
                context={'request': request},
            )
            if serializer.is_valid():
                partner = serializer.save()
                request.session['partner_application_id'] = partner.pk
                messages.success(request, 'Pendaftaran partner berhasil dikirim.')
                return redirect('partner_ui:registration-status')

            form = PartnerRegistrationForm(request.POST, request.FILES)
            messages.error(request, 'Pendaftaran partner gagal dikirim. Silakan periksa kembali data Anda.')
            extra = {}
            notice = _pending_email_notice(request)
            if notice is not None:
                extra['pending_email_notice'] = notice
            return render(
                request,
                'partners/register_partner.html',
                _registration_context(request, form, registration_errors=serializer.errors, **extra),
            )

        form = PartnerRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            partner = form.save(commit=False)
            if request.user.is_authenticated:
                partner.user = request.user
            partner.save()
            request.session['partner_application_id'] = partner.pk
            messages.success(request, 'Pendaftaran partner berhasil dikirim.')
            return redirect('partner_ui:registration-status')
    else:
        form = PartnerRegistrationForm()

    return render(request, 'partners/register_partner.html', _registration_context(request, form))


# Isian teks yang dicek saat klik Lanjutkan. Berkas dicek di browser.
STEP_CHECK_FIELDS = (
    'account_email', 'password', 'confirm_password',
    'nama_usaha', 'kategori_usaha', 'unit_usaha_id', 'deskripsi_usaha', 'alamat_usaha',
    'nomor_telepon_usaha', 'email_usaha',
    'nama_lengkap', 'nik', 'tempat_lahir', 'tanggal_lahir',
)


@sensitive_post_parameters()
@never_cache
@require_POST
def check_step(request):
    """Cek isian sampai langkah yang sedang dibuka saat klik Lanjutkan (T39).

    Memakai serializer pendaftaran yang sama dengan saat dikirim, jadi aturan
    seperti email dan NIK sudah terdaftar tidak baru muncul setelah Konfirmasi.
    Tidak ada data yang disimpan.
    """
    data = {name: request.POST[name] for name in STEP_CHECK_FIELDS if name in request.POST}
    if not data.get('unit_usaha_id'):
        data.pop('unit_usaha_id', None)  # unit usaha opsional
    serializer = PartnerRegistrationSerializer(data=data, partial=True, context={'request': request})
    serializer.is_valid()
    return JsonResponse({'errors': {name: str(errors[0]) for name, errors in serializer.errors.items()}})


def _status_lookup_page(request, email='', error=None):
    return render(request, 'partners/registration_status.html', {
        'active_page': 'my_store',
        'lookup_mode': True,
        'lookup_email': email,
        'lookup_error': error,
    })


@never_cache
def registration_status(request):
    """Status pendaftaran, dicari lewat email usaha atau pendaftaran di browser ini.

    Nomor partner tidak diterima dari URL, supaya data pendaftar lain tidak
    bisa dibuka dengan menebak angka.
    """
    if 'email' in request.GET:
        email = request.GET['email'].strip()
        if not email:
            return _status_lookup_page(request, error=MSG_EMAIL_REQUIRED)
        try:
            validate_email(email)
        except ValidationError:
            return _status_lookup_page(request, email, email_format_message(email))
        partner = Partner.objects.filter(email_usaha__iexact=email).order_by('-created_at').first()
        if partner is None:
            return _status_lookup_page(request, email, MSG_REGISTRATION_NOT_FOUND)
    else:
        application_id = request.session.get('partner_application_id')
        partner = None
        if request.GET.get('lookup') != '1' and application_id is not None:
            partner = Partner.objects.filter(pk=application_id).first()
        if partner is None:
            return _status_lookup_page(request)

    return render(
        request,
        'partners/registration_status.html',
        {
            'active_page': 'my_store',
            'partner': partner,
            'submitted_at': timezone.localtime(partner.created_at) if partner.created_at else None,
        },
    )


def openapi_yaml(request):
    openapi_file = settings.BASE_DIR / 'docs' / 'openapi.yaml'
    if not openapi_file.exists():
        raise Http404('File docs/openapi.yaml tidak ditemukan.')
    return HttpResponse(openapi_file.read_text(encoding='utf-8'), content_type='text/yaml')


def api_docs(request):
    html_content = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <title>Dokumentasi API Modul M3 - Araya Business Hub</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css" />
  <style>
    body { margin: 0; background: #fafafa; }
  </style>
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
  <script>
    window.onload = () => {
      window.ui = SwaggerUIBundle({
        url: '/api/m3/v1/openapi.yaml',
        dom_id: '#swagger-ui',
        deepLinking: true,
        presets: [
          SwaggerUIBundle.presets.apis,
          SwaggerUIBundle.SwaggerUIStandalonePreset
        ],
      });
    };
  </script>
</body>
</html>"""
    return HttpResponse(html_content, content_type='text/html')


class PartnerListCreateView(APIView):
    """
    Endpoint Modul 3:
    POST /api/m3/v1/partners -> Pendaftaran partner baru (M3-US1).
    GET  /api/m3/v1/partners -> Daftar partner terverifikasi untuk katalog M5 (K-06).
    """
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request, *args, **kwargs):
        # K-06 publik: hanya partner terverifikasi dan field publik (T37).
        return catalog_list(request)

    def post(self, request, *args, **kwargs):
        serializer = PartnerRegistrationSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            partner = serializer.save()
            request.session['partner_application_id'] = partner.pk
            return Response(
                {
                    "success": True,
                    "status": "success",
                    "message": "Pendaftaran partner berhasil dikirim dan menunggu verifikasi.",
                    "data": serializer.data
                },
                status=status.HTTP_201_CREATED
            )

        raw_errors = serializer.errors
        fields_error = {}
        for key, errs in raw_errors.items():
            if isinstance(errs, list) and len(errs) > 0:
                fields_error[key] = str(errs[0])
            else:
                fields_error[key] = str(errs)

        # Analisis kode galat sesuai Panduan API Bersama
        email_errors = raw_errors.get('email_usaha', [])
        email_err_str = ' '.join(str(e) for e in email_errors).lower()
        # Email akun dobel diperlakukan sama dengan email usaha dobel (409, DEF-001 QA).
        akun_err_str = ' '.join(str(e) for e in raw_errors.get('account_email', [])).lower()
        nik_err_str = ' '.join(str(e) for e in raw_errors.get('nik', [])).lower()

        if ('sudah terdaftar' in email_err_str or 'already exists' in email_err_str
                or 'sudah terdaftar' in akun_err_str):
            error_code = 'EMAIL_DUPLICATE'
            message = 'Email sudah terdaftar.'
            http_status = status.HTTP_409_CONFLICT
        elif 'sudah terdaftar' in nik_err_str:
            error_code = 'NIK_DUPLICATE'
            message = 'NIK sudah terdaftar.'
            http_status = status.HTTP_409_CONFLICT
        elif 'tidak valid' in email_err_str or 'valid email' in email_err_str:
            error_code = 'EMAIL_INVALID'
            message = 'Format email tidak valid.'
            http_status = status.HTTP_422_UNPROCESSABLE_ENTITY
        else:
            error_code = 'VALIDATION_ERROR'
            message = 'Isian tidak lolos validasi. Periksa kelengkapan data.'
            http_status = status.HTTP_422_UNPROCESSABLE_ENTITY

        return Response(
            {
                "success": False,
                "status": "error",
                "message": message,
                "error": {
                    "code": error_code,
                    "message": message,
                    "fields": fields_error
                },
                "errors": fields_error
            },
            status=http_status
        )


class PartnerRegistrationView(APIView):
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def post(self, request, *args, **kwargs):
        serializer = PartnerRegistrationSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            partner = serializer.save()
            request.session['partner_application_id'] = partner.pk
            return Response(
                {
                    'status': 'success',
                    'message': 'Pendaftaran partner berhasil dikirim dan menunggu verifikasi.',
                    'data': serializer.data,
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(
            {
                'status': 'error',
                'message': 'Pendaftaran gagal. Silakan periksa kembali data yang diisi.',
                'errors': serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
