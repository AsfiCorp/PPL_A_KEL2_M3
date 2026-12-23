"""Halaman admin M3 (T25, T26, T27). Login dan hak akses dari M1, lihat admin_auth.py.

Aksi setujui, tolak, tangguhkan, dan aktifkan menjalankan view API yang sama
(admin_api.py), supaya aturan, akun M1, email, dan event ke M5 tidak berbeda.
"""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .admin_api import (
    AdminAppealRejectView,
    AdminPartnerActivateView,
    AdminPartnerApproveView,
    AdminPartnerEmailView,
    AdminPartnerM1AccountView,
    AdminPartnerReportRejectView,
    AdminPartnerRejectView,
    AdminPartnerSuspendView,
    _file_url,
)
from .admin_auth import SESSION_TOKEN, admin_page, error_page, session_expired
from .authentication import PERM_VENDOR_VIEW
from . import m2_client
from .models import Partner, PartnerAppeal, PartnerReport, PartnerStatusLog


STATUS_FILTERS = {
    "pending": ("pending",),
    "verified": ("terverifikasi", "approve", "active"),
    "rejected": ("ditolak", "reject"),
    "inactive": ("ditangguhkan", "suspend"),
}
STATUS_LABELS = {
    "pending": ("Menunggu Persetujuan", "pending"),
    "terverifikasi": ("Terverifikasi", "verified"),
    "approve": ("Terverifikasi", "verified"),
    "active": ("Terverifikasi", "verified"),
    "ditolak": ("Ditolak", "rejected"),
    "reject": ("Ditolak", "rejected"),
    "ditangguhkan": ("Ditangguhkan", "inactive"),
    "suspend": ("Ditangguhkan", "inactive"),
}
MSG_EMAIL_GAGAL = "Status partner sudah berubah, tetapi email ke partner gagal dikirim."
MSG_EMAIL_BANDING_GAGAL = "Banding sudah ditolak, tetapi email ke partner gagal dikirim."


def _status_meta(partner):
    label, css_class = STATUS_LABELS.get(
        partner.status,
        (partner.get_status_display(), "inactive"),
    )
    partner.admin_status_label = label
    partner.admin_status_class = css_class
    partner.admin_contact_name = (
        partner.penanggung_jawab_nama or partner.nama_lengkap or "—"
    )
    # Sudah disetujui, tetapi akun loginnya belum ada di M1 (T26).
    partner.admin_waiting_m1 = css_class in ("verified", "inactive") and not partner.m1_user_id
    return partner


def _full_nik(partner):
    return partner.penanggung_jawab_nik or partner.nik or ""


def _masked_nik(partner):
    """Hanya 4 angka terakhir, sesuai Figma T19. Admin bisa membukanya dengan tombol mata."""
    nik = _full_nik(partner)
    return f"•••• •••• •••• {nik[-4:]}" if nik else "—"


def _partner_detail_context(partner, **extra):
    return {
        "partner": _status_meta(partner),
        "account_email": partner.email_login,
        "unit_usaha_nama": m2_client.unit_usaha_name(partner.unit_usaha_id),
        "full_nik": _full_nik(partner),
        "masked_nik": _masked_nik(partner),
        "profile_url": _file_url(partner.profil_usaha),
        "ktp_url": _file_url(partner.foto_ktp) or _file_url(partner.ktp),
        "selfie_url": _file_url(partner.foto_memegang_ktp) or _file_url(partner.foto_pemegang_ktp),
        "ktp_is_image": bool(partner.foto_ktp),
        "selfie_is_image": bool(partner.foto_memegang_ktp),
        **extra,
    }


def _admin_context(request, **context):
    return {
        "admin_name": request.m1_user.name or "Administrator",
        **context,
    }


def _run_action(api_view, request, pk, done_url, email_warning=MSG_EMAIL_GAGAL):
    """Jalankan aksi lewat view API. Kembalikan (respons halaman, pesan error isian)."""
    request.META["HTTP_AUTHORIZATION"] = f"Bearer {request.session[SESSION_TOKEN]}"
    django_user = request.user
    response = api_view.as_view()(request, pk=pk)
    request.user = django_user  # DRF menimpanya dengan M1User, sedangkan template butuh user Django
    body, status = response.data, response.status_code
    if status == 200:
        messages.success(request, body["message"])
        m1_account = body.get("m1_account")
        if m1_account and not m1_account["created"]:
            messages.warning(request, m1_account["message"])
        if body.get("email_terkirim") is False:
            messages.warning(request, email_warning)
        return redirect(done_url), None
    message = body["error"]["message"]
    if status == 422:
        return None, message
    if status == 401:
        return session_expired(request), None
    if status == 404:
        raise Http404(message)
    if status in (403, 503):
        return error_page(request, status, message), None
    messages.error(request, message)
    return redirect(done_url), None


def _render_partner_list(request, mode, extra_context=None):
    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "all")
    category_filter = request.GET.get("category", "")
    partner_id = request.GET.get("partner_id", "").strip()

    if mode == "verification":
        allowed_status_filters = ("all", *STATUS_FILTERS)
        base_queryset = Partner.objects.all()
    else:
        allowed_status_filters = ("all", "verified", "inactive")
        base_queryset = Partner.objects.filter(
            status__in=(*STATUS_FILTERS["verified"], *STATUS_FILTERS["inactive"])
        )

    if status_filter not in allowed_status_filters:
        status_filter = "all"
    if query:
        search = (
            Q(nama_usaha__icontains=query)
            | Q(email_usaha__icontains=query)
            | Q(email_akun__icontains=query)
            | Q(penanggung_jawab_nama__icontains=query)
            | Q(nama_lengkap__icontains=query)
        )
        if query.isdigit():
            search |= Q(pk=int(query))
        base_queryset = base_queryset.filter(search)
    if status_filter in STATUS_FILTERS:
        base_queryset = base_queryset.filter(status__in=STATUS_FILTERS[status_filter])
    if category_filter in dict(Partner.KategoriUsaha.choices):
        base_queryset = base_queryset.filter(kategori_usaha=category_filter)
    else:
        category_filter = ""

    if mode == "management" and partner_id:
        if partner_id.isdigit():
            base_queryset = base_queryset.filter(pk=int(partner_id))
        else:
            base_queryset = base_queryset.none()

    ordering = ("-created_at", "-id")
    sort = request.GET.get("urut", "")
    if mode == "management":
        # Tanda banding dan jumlah laporan baru di setiap baris (T27).
        base_queryset = base_queryset.annotate(
            banding_menunggu=Exists(PartnerAppeal.objects.filter(
                partner=OuterRef("pk"), status=PartnerAppeal.Status.MENUNGGU,
            )),
            laporan_baru=Count("reports", filter=Q(reports__status=PartnerReport.Status.BARU)),
        )
        if sort == "laporan":
            ordering = ("-laporan_baru", *ordering)
        else:
            sort = ""

    paginator = Paginator(base_queryset.order_by(*ordering), 10)
    page_obj = paginator.get_page(request.GET.get("page"))
    for partner in page_obj.object_list:
        _status_meta(partner)

    context = _admin_context(
        request,
        page_title="Verifikasi Pendaftaran Partner" if mode == "verification" else "Kelola Partner",
        active_menu="partners" if mode == "verification" else "manage",
        mode=mode,
        page_obj=page_obj,
        query=query,
        status_filter=status_filter,
        category_filter=category_filter,
        partner_id=partner_id,
        sort=sort,
        categories=Partner.KategoriUsaha.choices,
        total_partners=Partner.objects.count(),
        pending_count=Partner.objects.filter(status__in=STATUS_FILTERS["pending"]).count(),
        verified_count=Partner.objects.filter(status__in=STATUS_FILTERS["verified"]).count(),
        inactive_count=Partner.objects.filter(status__in=STATUS_FILTERS["inactive"]).count(),
    )
    if extra_context:
        context.update(extra_context)
    return render(request, "partners/admin_partner_list.html", context)


@admin_page(PERM_VENDOR_VIEW)
def admin_dashboard(request):
    total = Partner.objects.count()
    verified = Partner.objects.filter(status__in=STATUS_FILTERS["verified"]).count()
    pending = Partner.objects.filter(status__in=STATUS_FILTERS["pending"]).count()
    inactive = Partner.objects.filter(status__in=STATUS_FILTERS["inactive"]).count()
    recent_logs = PartnerStatusLog.objects.select_related("partner").order_by("-created_at")[:6]
    activity_labels = {
        "REGISTRASI_BARU": "Pengajuan partner baru",
        "pending": "Menunggu persetujuan",
        "terverifikasi": "Pendaftaran disetujui",
        "approve": "Pendaftaran disetujui",
        "active": "Pendaftaran disetujui",
        "ditolak": "Pendaftaran ditolak",
        "ditangguhkan": "Partner ditangguhkan",
    }
    for log in recent_logs:
        log.admin_activity_label = activity_labels.get(
            log.status_sesudah,
            activity_labels.get(log.aksi, "Status partner diperbarui"),
        )
    return render(
        request,
        "partners/admin_dashboard.html",
        _admin_context(
            request,
            page_title="Dashboard",
            active_menu="dashboard",
            total_partners=total,
            active_partners=verified,
            pending_partners=pending,
            inactive_partners=inactive,
            pending_count=pending,
            recent_logs=recent_logs,
        ),
    )


@admin_page(PERM_VENDOR_VIEW)
def partner_verification_list(request):
    return _render_partner_list(request, "verification")


@admin_page(PERM_VENDOR_VIEW)
def partner_management_list(request):
    extra = {}
    if request.method == "GET":
        extra = {
            "suspension_error": request.GET.get("suspension_error", ""),
            "suspension_partner_id": request.GET.get("suspension_partner_id", ""),
        }
    return _render_partner_list(request, "management", extra)


@admin_page(PERM_VENDOR_VIEW)
def partner_verification_detail(request, pk):
    partner = get_object_or_404(Partner, pk=pk)
    return render(
        request,
        "partners/admin_partner_detail.html",
        _admin_context(
            request,
            page_title="Pratinjau pendaftaran partner",
            active_menu="partners",
            mode="verification",
            **_partner_detail_context(partner),
        ),
    )


def _managed_partner(pk):
    return get_object_or_404(
        Partner,
        pk=pk,
        status__in=(*STATUS_FILTERS["verified"], *STATUS_FILTERS["inactive"]),
    )


def _render_managed_detail(request, partner, **extra):
    """Detail Kelola Partner: data partner, banding, dan laporan pembeli (T27)."""
    appeals = list(partner.appeals.order_by("-created_at", "-id"))
    pending_appeal = next((a for a in appeals if a.status == PartnerAppeal.Status.MENUNGGU), None)
    kategori = dict(PartnerReport.Kategori.choices)
    new_reports = partner.reports.filter(status=PartnerReport.Status.BARU)
    report_recap = [
        {"label": kategori.get(row["kategori"], row["kategori"]), "jumlah": row["jumlah"]}
        for row in new_reports.values("kategori").annotate(jumlah=Count("id")).order_by("-jumlah", "kategori")
    ]
    return render(
        request,
        "partners/admin_partner_detail.html",
        _admin_context(
            request,
            page_title="Informasi partner",
            active_menu="manage",
            mode="management",
            pending_appeal=pending_appeal,
            past_appeals=[a for a in appeals if a is not pending_appeal],
            new_report_count=sum(row["jumlah"] for row in report_recap),
            report_recap=report_recap,
            reports=partner.reports.order_by("-created_at", "-id")[:20],
            **_partner_detail_context(partner),
            **extra,
        ),
    )


@admin_page(PERM_VENDOR_VIEW)
def managed_partner_detail(request, pk):
    return _render_managed_detail(request, _managed_partner(pk))


@admin_page()
@require_POST
def approve_partner(request, pk):
    page, _ = _run_action(AdminPartnerApproveView, request, pk, "partner_ui:partner-verification-list")
    return page


@admin_page()
@require_POST
def retry_m1_account(request, pk):
    """Tombol Coba Lagi untuk partner yang akun loginnya gagal dibuat di M1."""
    detail_url = reverse("partner_ui:partner-verification-detail", args=[pk])
    page, _ = _run_action(AdminPartnerM1AccountView, request, pk, detail_url)
    return page


@admin_page()
@require_POST
def reject_partner(request, pk):
    page, error = _run_action(AdminPartnerRejectView, request, pk, "partner_ui:partner-verification-list")
    if page is not None:
        return page
    partner = get_object_or_404(Partner, pk=pk)
    return render(
        request,
        "partners/admin_partner_detail.html",
        _admin_context(
            request,
            page_title="Pratinjau pendaftaran partner",
            active_menu="partners",
            mode="verification",
            rejection_reason=request.POST.get("alasan_penolakan", ""),
            rejection_error=error,
            **_partner_detail_context(partner),
        ),
    )


@admin_page()
@require_POST
def suspend_partner(request, pk):
    page, error = _run_action(AdminPartnerSuspendView, request, pk, "partner_ui:partner-management-list")
    if page is not None:
        return page
    return _render_partner_list(
        request,
        "management",
        {
            "suspension_error": error,
            "suspension_partner_id": str(pk),
            "suspension_reason": request.POST.get("alasan_penangguhan", ""),
        },
    )


@admin_page()
@require_POST
def reactivate_partner(request, pk):
    page, _ = _run_action(AdminPartnerActivateView, request, pk, "partner_ui:partner-management-list")
    return page


@admin_page()
@require_POST
def resend_suspension_email(request, pk):
    """Kirim Ulang Email penangguhan dengan link banding yang sama (T27)."""
    detail_url = reverse("partner_ui:managed-partner-detail", args=[pk])
    page, _ = _run_action(AdminPartnerEmailView, request, pk, detail_url)
    return page


@admin_page()
@require_POST
def ignore_reports(request, pk):
    """Abaikan semua laporan pembeli yang masih baru (T27)."""
    detail_url = reverse("partner_ui:managed-partner-detail", args=[pk])
    page, _ = _run_action(AdminPartnerReportRejectView, request, pk, detail_url)
    return page


@admin_page()
@require_POST
def reject_appeal(request, pk):
    """Tolak banding dengan alasan wajib. `pk` adalah id banding (T27)."""
    appeal = get_object_or_404(PartnerAppeal.objects.select_related("partner"), pk=pk)
    detail_url = reverse("partner_ui:managed-partner-detail", args=[appeal.partner_id])
    page, error = _run_action(
        AdminAppealRejectView, request, pk, detail_url, email_warning=MSG_EMAIL_BANDING_GAGAL,
    )
    if page is not None:
        return page
    return _render_managed_detail(
        request, _managed_partner(appeal.partner_id),
        appeal_error=error, appeal_reason=request.POST.get("alasan", ""),
    )
