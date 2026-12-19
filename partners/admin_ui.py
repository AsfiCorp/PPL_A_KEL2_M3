from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .admin_api import _file_url
from .admin_auth import admin_staff_required
from .admin_forms import AdminPartnerEditForm
from .models import Partner, PartnerStatusLog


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
STATUS_REQUIRED = "Status partner tidak sesuai untuk aksi ini."
REJECTION_REASON_REQUIRED = "Alasan penolakan wajib diisi."
SUSPENSION_REASON_REQUIRED = "Alasan penangguhan wajib diisi."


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
    return partner


def _partner_detail_context(partner, **extra):
    try:
        account_email = partner.user.email if partner.user_id else partner.email_usaha
    except ObjectDoesNotExist:
        account_email = partner.email_usaha
    return {
        "partner": _status_meta(partner),
        "account_email": account_email,
        "profile_url": _file_url(partner.profil_usaha),
        "ktp_url": _file_url(partner.foto_ktp) or _file_url(partner.ktp),
        "selfie_url": _file_url(partner.foto_memegang_ktp) or _file_url(partner.foto_pemegang_ktp),
        "ktp_is_image": bool(partner.foto_ktp),
        "selfie_is_image": bool(partner.foto_memegang_ktp),
        **extra,
    }


def _admin_context(request, **context):
    return {
        "admin_name": request.user.get_short_name() or request.user.get_username(),
        **context,
    }


def _set_last_status_log_admin(partner, admin_id, previous_log_id):
    PartnerStatusLog.objects.filter(
        partner=partner,
        id__gt=previous_log_id,
    ).update(admin_id=admin_id)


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

    paginator = Paginator(base_queryset.order_by("-created_at", "-id"), 10)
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
        categories=Partner.KategoriUsaha.choices,
        total_partners=Partner.objects.count(),
        pending_count=Partner.objects.filter(status__in=STATUS_FILTERS["pending"]).count(),
        verified_count=Partner.objects.filter(status__in=STATUS_FILTERS["verified"]).count(),
        inactive_count=Partner.objects.filter(status__in=STATUS_FILTERS["inactive"]).count(),
    )
    if extra_context:
        context.update(extra_context)
    return render(request, "partners/admin_partner_list.html", context)


@admin_staff_required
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


@admin_staff_required
def partner_verification_list(request):
    return _render_partner_list(request, "verification")


@admin_staff_required
def partner_management_list(request):
    extra = {}
    if request.method == "GET":
        extra = {
            "suspension_error": request.GET.get("suspension_error", ""),
            "suspension_partner_id": request.GET.get("suspension_partner_id", ""),
        }
    return _render_partner_list(request, "management", extra)


@admin_staff_required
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


@admin_staff_required
def managed_partner_detail(request, pk):
    partner = get_object_or_404(
        Partner,
        pk=pk,
        status__in=(*STATUS_FILTERS["verified"], *STATUS_FILTERS["inactive"]),
    )
    return render(
        request,
        "partners/admin_partner_detail.html",
        _admin_context(
            request,
            page_title="Informasi partner",
            active_menu="manage",
            mode="management",
            **_partner_detail_context(partner),
        ),
    )


@admin_staff_required
@require_POST
def approve_partner(request, pk):
    with transaction.atomic():
        partner = get_object_or_404(Partner.objects.select_for_update(), pk=pk)
        if partner.status != Partner.StatusPendaftaran.PENDING:
            messages.error(request, STATUS_REQUIRED)
            return redirect("partner_ui:partner-verification-detail", pk=partner.pk)
        previous_log_id = partner.status_logs.order_by("-id").values_list("id", flat=True).first() or 0
        partner.status = Partner.StatusPendaftaran.TERVERIFIKASI
        partner.save()
        _set_last_status_log_admin(partner, request.user.pk, previous_log_id)

    messages.success(request, "Pendaftaran partner berhasil disetujui dan kini tampil sebagai partner terverifikasi.")
    return redirect("partner_ui:partner-verification-list")


@admin_staff_required
@require_POST
def reject_partner(request, pk):
    reason = request.POST.get("alasan_penolakan", "").strip()
    with transaction.atomic():
        partner = get_object_or_404(Partner.objects.select_for_update(), pk=pk)
        if partner.status != Partner.StatusPendaftaran.PENDING:
            messages.error(request, STATUS_REQUIRED)
            return redirect("partner_ui:partner-verification-detail", pk=partner.pk)
        if not reason:
            return render(
                request,
                "partners/admin_partner_detail.html",
                _admin_context(
                    request,
                    page_title="Pratinjau pendaftaran partner",
                    active_menu="partners",
                    mode="verification",
                    rejection_reason=request.POST.get("alasan_penolakan", ""),
                    rejection_error=REJECTION_REASON_REQUIRED,
                    **_partner_detail_context(partner),
                ),
            )

        previous_log_id = partner.status_logs.order_by("-id").values_list("id", flat=True).first() or 0
        partner.status = Partner.StatusPendaftaran.DITOLAK
        partner.alasan_penolakan = reason
        partner.password_encrypted = None
        partner.save()
        _set_last_status_log_admin(partner, request.user.pk, previous_log_id)

    messages.success(request, "Pendaftaran partner berhasil ditolak.")
    return redirect("partner_ui:partner-verification-list")


@admin_staff_required
@require_POST
def suspend_partner(request, pk):
    reason = request.POST.get("alasan_penangguhan", "").strip()
    with transaction.atomic():
        partner = get_object_or_404(Partner.objects.select_for_update(), pk=pk)
        if partner.status not in STATUS_FILTERS["verified"]:
            messages.error(request, STATUS_REQUIRED)
            return redirect("partner_ui:partner-management-list")
        if not reason:
            return _render_partner_list(
                request,
                "management",
                {
                    "suspension_error": SUSPENSION_REASON_REQUIRED,
                    "suspension_partner_id": str(partner.pk),
                    "suspension_reason": request.POST.get("alasan_penangguhan", ""),
                    "suspension_reason": request.POST.get("alasan_penangguhan", ""),
                },
            )

        previous_log_id = partner.status_logs.order_by("-id").values_list("id", flat=True).first() or 0
        partner.status = Partner.StatusPendaftaran.DITANGGUHKAN
        partner.alasan_penangguhan = reason
        partner.save()
        _set_last_status_log_admin(partner, request.user.pk, previous_log_id)

    messages.success(request, "Partner berhasil ditangguhkan dan tidak lagi ditampilkan di katalog.")
    return redirect("partner_ui:partner-management-list")


@admin_staff_required
@require_POST
def reactivate_partner(request, pk):
    with transaction.atomic():
        partner = get_object_or_404(Partner.objects.select_for_update(), pk=pk)
        if partner.status not in STATUS_FILTERS["inactive"]:
            messages.error(request, STATUS_REQUIRED)
            return redirect("partner_ui:partner-management-list")
        previous_log_id = partner.status_logs.order_by("-id").values_list("id", flat=True).first() or 0
        partner.status = Partner.StatusPendaftaran.TERVERIFIKASI
        partner.alasan_penangguhan = None
        partner.save()
        _set_last_status_log_admin(partner, request.user.pk, previous_log_id)

    messages.success(request, "Partner berhasil diaktifkan kembali.")
    return redirect("partner_ui:partner-management-list")


@admin_staff_required
def edit_partner(request, pk):
    partner = get_object_or_404(
        Partner,
        pk=pk,
        status__in=(*STATUS_FILTERS["verified"], *STATUS_FILTERS["inactive"]),
    )
    if request.method == "POST":
        form = AdminPartnerEditForm(request.POST, request.FILES, instance=partner)
        if form.is_valid():
            form.save()
            messages.success(request, "Informasi partner berhasil diperbarui.")
            return redirect("partner_ui:partner-management-list")
    else:
        form = AdminPartnerEditForm(instance=partner)
    return render(
        request,
        "partners/admin_partner_edit.html",
        _admin_context(
            request,
            page_title="Ubah informasi partner",
            active_menu="manage",
            partner=partner,
            form=form,
        ),
    )
