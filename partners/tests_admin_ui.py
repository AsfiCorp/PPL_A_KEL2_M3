"""Test halaman admin M3 (T25, T26, T27) dengan login M1. M1 dan M5 selalu di-mock."""
from unittest import mock

from django.core import mail
from django.test import Client, override_settings
from django.urls import reverse

from .authentication import MSG_FORBIDDEN, MSG_M1_UNAVAILABLE
from .m1_client import M1RequestError, M1Unavailable
from .models import Partner, PartnerAppeal, PartnerReport, PartnerStatusLog
from .passwords import encrypt_password
from .tests_admin import ALL_SLUGS, ME_ADMIN, ME_PARTNER, AdminApiTestBase

ALASAN = "Pelanggaran kebijakan platform."


class AdminUITestBase(AdminApiTestBase):
    """Login admin, hak akses, dan pembuat data partner untuk test halaman admin."""

    def setUp(self):
        super().setUp()
        self.client = Client()
        self.sign_in()
        self.pending = self.make_partner("pending", "Toko Menunggu")
        self.verified = self.make_partner(
            "verified",
            "Toko Aktif",
            status=Partner.StatusPendaftaran.TERVERIFIKASI,
        )

    def sign_in(self):
        session = self.client.session
        session["m1_token"] = "token-admin"
        session.save()

    def sign_out(self):
        self.client.cookies.clear()

    def set_slugs(self, *slugs):
        self.get_me.return_value = {**ME_ADMIN, "permissions": list(slugs)}

    def make_partner(self, suffix, name, status=Partner.StatusPendaftaran.PENDING, **extra):
        data = {
            "nama_usaha": name,
            "kategori_usaha": Partner.KategoriUsaha.PRODUK,
            "deskripsi_usaha": "Produk lokal berkualitas.",
            "alamat_usaha": "Jl. Merdeka No. 1",
            "nomor_telepon_usaha": "081234567890",
            "email_usaha": f"{suffix}@example.test",
            "nama_lengkap": "Pemilik Contoh",
            "nik": "3273010101010001",
            "status": status,
            "password_encrypted": encrypt_password("Rahasia123"),
        }
        data.update(extra)
        return Partner.objects.create(**data)


class PartnerAdminUITestCase(AdminUITestBase):
    def test_admin_pages_require_login(self):
        self.sign_out()
        url = reverse("partner_ui:admin-dashboard")

        response = self.client.get(url)

        self.assertRedirects(
            response,
            f"{reverse('partner_ui:admin-login')}?next={url}",
        )

    def test_sign_in_with_m1_account(self):
        self.sign_out()
        page = self.client.get(reverse("partner_ui:admin-login"))
        with mock.patch("partners.m1_client.login", return_value="token-baru") as login:
            response = self.client.post(
                reverse("partner_ui:admin-login"),
                {"username": "admin@example.test", "password": "rahasia"},
            )

        self.assertContains(page, "Selamat datang kembali")
        login.assert_called_once_with("admin@example.test", "rahasia")
        self.assertRedirects(response, reverse("partner_ui:admin-dashboard"))
        self.assertEqual(self.client.session["m1_token"], "token-baru")

    def test_wrong_password_and_m1_down_show_message(self):
        self.sign_out()
        url, data = reverse("partner_ui:admin-login"), {"username": "a@b.test", "password": "x"}
        with mock.patch("partners.m1_client.login", return_value=None):
            self.assertContains(self.client.post(url, data), "Email atau kata sandi salah.")
        with mock.patch("partners.m1_client.login", side_effect=M1Unavailable()):
            self.assertContains(self.client.post(url, data), MSG_M1_UNAVAILABLE)
        self.assertNotIn("m1_token", self.client.session)

    def test_account_without_m3_permission_cannot_sign_in(self):
        self.sign_out()
        self.get_me.return_value = ME_PARTNER
        with mock.patch("partners.m1_client.login", return_value="token-partner"):
            response = self.client.post(
                reverse("partner_ui:admin-login"), {"username": "a@b.test", "password": "x"}
            )

        self.assertContains(response, "Akun ini tidak memiliki akses administrator.")
        self.assertNotIn("m1_token", self.client.session)

    def test_sign_in_with_m1_portal_token(self):
        self.sign_out()
        url = reverse("partner_ui:admin-login-m1")
        target = reverse("partner_ui:partner-management-list")

        self.assertRedirects(self.client.post(url, {"token": "token-portal", "next": target}), target)
        self.assertEqual(self.client.session["m1_token"], "token-portal")
        outside = self.client.post(url, {"token": "token-portal", "next": "https://jahat.test/"})
        self.assertRedirects(outside, reverse("partner_ui:admin-dashboard"))

    def test_portal_sign_in_needs_csrf_and_valid_token(self):
        url = reverse("partner_ui:admin-login-m1")
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post(url, {"token": "token-portal"}).status_code, 403)
        self.sign_out()
        self.get_me.return_value = None
        self.assertEqual(self.client.post(url, {"token": "palsu"}).status_code, 200)
        self.assertNotIn("m1_token", self.client.session)

    def test_logout_revokes_only_tokens_made_by_m3(self):
        with mock.patch("partners.m1_client.logout") as logout:
            self.client.post(reverse("partner_ui:admin-logout"))
            logout.assert_not_called()
            self.assertNotIn("m1_token", self.client.session)
            with mock.patch("partners.m1_client.login", return_value="token-baru"):
                self.client.post(
                    reverse("partner_ui:admin-login"), {"username": "a@b.test", "password": "x"}
                )
            self.client.post(reverse("partner_ui:admin-logout"))
            logout.assert_called_once_with("token-baru")

    def test_expired_token_and_m1_down(self):
        url = reverse("partner_ui:admin-dashboard")
        self.get_me.side_effect = M1Unavailable()
        self.assertContains(self.client.get(url), MSG_M1_UNAVAILABLE, status_code=503)
        self.get_me.side_effect = None
        self.get_me.return_value = None
        self.assertRedirects(
            self.client.get(url), f"{reverse('partner_ui:admin-login')}?next={url}"
        )
        self.assertNotIn("m1_token", self.client.session)

    def test_each_page_and_action_needs_its_own_slug(self):
        cases = [
            ("get", "admin-dashboard", [], "partner.vendor.view"),
            ("get", "partner-verification-list", [], "partner.vendor.view"),
            ("get", "partner-management-list", [], "partner.vendor.view"),
            ("post", "partner-verification-approve", [self.pending.pk], "partner.vendor.approve"),
            ("post", "partner-verification-reject", [self.pending.pk], "partner.vendor.reject"),
            ("post", "partner-m1-account", [self.verified.pk], "partner.vendor.approve"),
            ("post", "partner-suspend", [self.verified.pk], "partner.vendor.suspend"),
            ("post", "partner-reactivate", [self.verified.pk], "partner.vendor.activate"),
        ]
        for method, name, args, slug in cases:
            with self.subTest(name):
                self.set_slugs(*[item for item in ALL_SLUGS if item != slug])
                response = getattr(self.client, method)(
                    reverse(f"partner_ui:{name}", args=args),
                    {"alasan_penolakan": ALASAN, "alasan_penangguhan": ALASAN},
                )
                self.assertContains(response, MSG_FORBIDDEN, status_code=403)
        self.pending.refresh_from_db()
        self.verified.refresh_from_db()
        self.assertEqual(self.pending.status, "pending")
        self.assertEqual(self.verified.status, "terverifikasi")

    def test_dashboard_summarizes_partner_states_and_has_admin_navigation(self):
        response = self.client.get(reverse("partner_ui:admin-dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Total partner")
        self.assertContains(response, "Partner aktif")
        self.assertContains(response, "Verifikasi partner")
        self.assertContains(response, "Kelola Partner")

    def test_verification_list_and_pending_detail_show_decision_actions(self):
        response = self.client.get(reverse("partner_ui:partner-verification-list"))
        detail = self.client.get(
            reverse("partner_ui:partner-verification-detail", args=[self.pending.pk])
        )

        self.assertContains(response, "Toko Menunggu")
        self.assertContains(response, "Pratinjau &amp; verifikasi")
        self.assertContains(detail, "Setujui")
        self.assertContains(detail, "Tolak")
        self.assertContains(detail, "Dokumen pendukung")

    def test_approval_sets_verified_status_and_partner_enters_public_catalog(self):
        response = self.client.post(
            reverse("partner_ui:partner-verification-approve", args=[self.pending.pk])
        )

        self.assertRedirects(response, reverse("partner_ui:partner-verification-list"))
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Partner.StatusPendaftaran.TERVERIFIKASI)
        catalog = self.client.get("/api/m3/v1/partners/")
        self.assertEqual(catalog.status_code, 200)
        self.assertIn(self.pending.pk, [item["id"] for item in catalog.data["data"]])
        log = PartnerStatusLog.objects.filter(partner=self.pending).order_by("-id").first()
        self.assertEqual(log.admin_id, ME_ADMIN["user_id"])

    @override_settings(M3_SERVICE_KEY="kunci-uji", M5_BASE_URL="https://m5.test")
    def test_approval_creates_m1_account_and_sends_event(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                reverse("partner_ui:partner-verification-approve", args=[self.pending.pk])
            )

        self.create_user.assert_called_once()
        self.assertEqual(self.create_user.call_args.args[0], "token-admin")
        self.event_post.assert_called()

    def test_approval_warns_when_m1_account_fails(self):
        self.create_user.side_effect = M1RequestError(500, {})
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("partner_ui:partner-verification-approve", args=[self.pending.pk]),
                follow=True,
            )

        self.assertIn("warning", [m.level_tag for m in response.context["messages"]])
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, "terverifikasi")

    def test_retry_m1_account_from_detail(self):
        detail_url = reverse("partner_ui:partner-verification-detail", args=[self.verified.pk])
        retry_url = reverse("partner_ui:partner-m1-account", args=[self.verified.pk])
        self.assertContains(self.client.get(detail_url), "Coba Lagi")
        # Label hanya di banner detail; tabel daftar mengikuti desain T19.
        management = self.client.get(reverse("partner_ui:partner-management-list"))
        self.assertNotContains(management, "Menunggu akun M1")
        self.assertNotContains(management, "Lihat pengajuan baru")  # sudah ada menu Partner di sidebar
        self.assertNotContains(
            self.client.get(reverse("partner_ui:partner-verification-detail", args=[self.pending.pk])),
            "Coba Lagi",
        )

        self.create_user.side_effect = M1Unavailable()
        failed = self.client.post(retry_url, follow=True)
        self.assertIn("error", [m.level_tag for m in failed.context["messages"]])
        self.assertContains(failed, "Coba Lagi")

        self.create_user.side_effect = None
        self.assertRedirects(self.client.post(retry_url), detail_url)
        self.verified.refresh_from_db()
        self.assertTrue(self.verified.m1_user_id)
        self.assertNotContains(self.client.get(detail_url), "Coba Lagi")

    def test_detail_masks_nik(self):
        detail = self.client.get(
            reverse("partner_ui:partner-verification-detail", args=[self.pending.pk])
        )
        self.assertContains(detail, "•••• •••• •••• 0001")
        # Nomor lengkap hanya ada di tombol mata, bukan di teks halaman.
        self.assertContains(detail, self.pending.nik, count=1)
        self.assertContains(detail, f'data-nik-toggle data-full="{self.pending.nik}"')

    def test_action_on_wrong_status_shows_error(self):
        response = self.client.post(
            reverse("partner_ui:partner-verification-approve", args=[self.verified.pk]), follow=True
        )

        self.assertIn("error", [m.level_tag for m in response.context["messages"]])
        self.create_user.assert_not_called()

    def test_rejection_without_reason_keeps_pending_and_shows_error(self):
        response = self.client.post(
            reverse("partner_ui:partner-verification-reject", args=[self.pending.pk]),
            {"alasan_penolakan": "   "},
        )

        self.assertContains(response, "Alasan penolakan wajib diisi.")
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Partner.StatusPendaftaran.PENDING)

    def test_rejection_saves_reason_and_hides_decision_actions_afterward(self):
        response = self.client.post(
            reverse("partner_ui:partner-verification-reject", args=[self.pending.pk]),
            {"alasan_penolakan": "Dokumen identitas tidak terbaca."},
        )

        self.assertRedirects(response, reverse("partner_ui:partner-verification-list"))
        self.pending.refresh_from_db()
        self.assertEqual(self.pending.status, Partner.StatusPendaftaran.DITOLAK)
        self.assertEqual(self.pending.alasan_penolakan, "Dokumen identitas tidak terbaca.")
        detail = self.client.get(
            reverse("partner_ui:partner-verification-detail", args=[self.pending.pk])
        )
        self.assertNotContains(detail, "Setujui")
        self.assertNotContains(detail, "Tolak")

    def test_non_pending_registration_has_no_approval_actions(self):
        response = self.client.get(
            reverse("partner_ui:partner-verification-detail", args=[self.verified.pk])
        )

        self.assertNotContains(response, "Setujui")
        self.assertNotContains(response, "Tolak")

    def test_management_filters_partner_and_suspension_requires_reason(self):
        response = self.client.get(
            reverse("partner_ui:partner-management-list"),
            {"partner_id": self.verified.pk, "category": "Produk", "status": "verified"},
        )
        self.assertContains(response, "Toko Aktif")
        self.assertContains(response, "Tangguhkan")

        rejected = self.client.post(
            reverse("partner_ui:partner-suspend", args=[self.verified.pk]),
            {"alasan_penangguhan": "  "},
        )
        self.assertContains(rejected, "Alasan penangguhan wajib diisi.")
        self.verified.refresh_from_db()
        self.assertEqual(self.verified.status, Partner.StatusPendaftaran.TERVERIFIKASI)

    def test_suspension_and_reactivation_change_visibility(self):
        suspended = self.client.post(
            reverse("partner_ui:partner-suspend", args=[self.verified.pk]),
            {"alasan_penangguhan": "Pelanggaran kebijakan platform."},
        )

        self.assertRedirects(suspended, reverse("partner_ui:partner-management-list"))
        self.verified.refresh_from_db()
        self.assertEqual(self.verified.status, Partner.StatusPendaftaran.DITANGGUHKAN)
        self.assertEqual(self.verified.alasan_penangguhan, "Pelanggaran kebijakan platform.")

        # Tanpa banding, partner tidak bisa diaktifkan kembali (aturan T23).
        self.client.post(reverse("partner_ui:partner-reactivate", args=[self.verified.pk]))
        self.verified.refresh_from_db()
        self.assertEqual(self.verified.status, Partner.StatusPendaftaran.DITANGGUHKAN)

        PartnerAppeal.objects.create(
            partner=self.verified, isi_banding="Produk bermasalah sudah kami tarik."
        )
        activated = self.client.post(
            reverse("partner_ui:partner-reactivate", args=[self.verified.pk])
        )
        self.assertRedirects(activated, reverse("partner_ui:partner-management-list"))
        self.verified.refresh_from_db()
        self.assertEqual(self.verified.status, Partner.StatusPendaftaran.TERVERIFIKASI)
        self.assertIsNone(self.verified.alasan_penangguhan)

    def test_admin_tidak_bisa_mengubah_data_partner(self):
        for name, args in (("partner-management-list", []), ("managed-partner-detail", [self.verified.pk])):
            response = self.client.get(reverse(f"partner_ui:{name}", args=args))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "/ubah/")
            self.assertContains(response, "Tangguhkan")
        response = self.client.post(f"/kelola-partner/{self.verified.pk}/ubah/", {"nama_usaha": "X"})
        self.assertEqual(response.status_code, 404)

    def test_konfirmasi_memakai_dialog_sendiri(self):
        for name, pk, label in (
            ("partner-verification-detail", self.pending.pk, "Setujui"),
            ("managed-partner-detail", self.verified.pk, "Aktifkan kembali"),
        ):
            Partner.objects.filter(pk=self.verified.pk).update(status="ditangguhkan")
            PartnerAppeal.objects.get_or_create(partner=self.verified, isi_banding="Sudah diperbaiki.")
            page = self.client.get(reverse(f"partner_ui:{name}", args=[pk]))
            self.assertContains(page, 'id="confirm-modal"', count=1)
            self.assertContains(page, f'data-confirm-label="{label}"', count=1)


class KelolaPartnerBandingLaporanTest(AdminUITestBase):
    """T27: banding, laporan pembeli, dan kirim ulang email di Kelola Partner."""

    def setUp(self):
        super().setUp()
        self.suspended = self.make_partner(
            "tangguh", "Toko Tangguh", status=Partner.StatusPendaftaran.TERVERIFIKASI,
        )
        self.suspended.status = Partner.StatusPendaftaran.DITANGGUHKAN
        self.suspended.alasan_penangguhan = ALASAN
        self.suspended.save()  # membuat log penangguhan, dipakai link banding di email
        self.detail_url = reverse("partner_ui:managed-partner-detail", args=[self.suspended.pk])

    def lapor(self, partner, kategori="penipuan", status="baru", n=1):
        for i in range(n):
            PartnerReport.objects.create(
                partner=partner, kategori=kategori, status=status,
                device_hash=f"d{partner.pk}{kategori}{i}", ip_hash="ip",
            )

    def banding(self, **extra):
        return PartnerAppeal.objects.create(
            partner=self.suspended, isi_banding="Pesanan sudah kami kirim semua.", **extra,
        )

    def test_daftar_menampilkan_tanda_dan_bisa_diurutkan(self):
        self.lapor(self.verified, n=2)
        self.lapor(self.verified, status="diabaikan")
        list_url = reverse("partner_ui:partner-management-list")
        page = self.client.get(list_url).content.decode()
        self.assertIn("2 laporan", page)
        self.assertNotIn("Ada banding", page)
        self.assertIn("Menunggu banding", page)  # ditangguhkan tanpa banding: tidak bisa diaktifkan
        self.assertNotIn(reverse("partner_ui:partner-reactivate", args=[self.suspended.pk]), page)

        self.banding()
        page = self.client.get(list_url).content.decode()
        self.assertIn("Ada banding", page)
        self.assertIn(reverse("partner_ui:partner-reactivate", args=[self.suspended.pk]), page)

        urut = self.client.get(list_url, {"urut": "laporan"})
        self.assertEqual(urut.context["page_obj"][0].pk, self.verified.pk)

    def test_detail_tanpa_banding_tombol_aktifkan_mati(self):
        page = self.client.get(self.detail_url)
        self.assertContains(page, "Partner belum mengajukan banding.")
        self.assertContains(page, 'type="button" disabled aria-describedby="aktifkan-catatan"')
        self.assertNotContains(page, "appeal-reject-modal")

    def test_detail_menampilkan_banding_dan_rekap_laporan(self):
        self.banding(link_bukti="https://contoh.test/bukti")
        PartnerAppeal.objects.create(
            partner=self.suspended, isi_banding="Banding pertama.", status="ditolak",
            alasan_penolakan="Bukti kurang.",
        )
        self.lapor(self.suspended, n=2)
        self.lapor(self.suspended, kategori="lainnya")
        page = self.client.get(self.detail_url)
        for text in ("Pesanan sudah kami kirim semua.", "https://contoh.test/bukti", "Riwayat banding",
                     "Bukti kurang.", "3 laporan baru", "Penipuan", "Lainnya", "Tolak banding"):
            self.assertContains(page, text)

    def test_tolak_banding_wajib_alasan(self):
        appeal = self.banding()
        url = reverse("partner_ui:appeal-reject", args=[appeal.pk])
        kosong = self.client.post(url, {"alasan": "  "})
        self.assertEqual(kosong.status_code, 200)
        self.assertContains(kosong, "Alasan penolakan banding wajib diisi.")
        self.assertContains(kosong, 'id="appeal-reject-modal" data-open-on-load="true"')
        appeal.refresh_from_db()
        self.assertEqual(appeal.status, "menunggu")

        res = self.client.post(url, {"alasan": "Bukti pengiriman belum ada."})
        self.assertRedirects(res, self.detail_url, fetch_redirect_response=False)
        appeal.refresh_from_db()
        self.suspended.refresh_from_db()
        self.assertEqual((appeal.status, appeal.alasan_penolakan), ("ditolak", "Bukti pengiriman belum ada."))
        self.assertEqual(self.suspended.status, "ditangguhkan")
        self.assertEqual(mail.outbox[-1].to, [self.suspended.email_usaha])
        self.assertContains(self.client.get(self.detail_url), "Banding ditolak.")

    def test_abaikan_laporan_baru(self):
        self.lapor(self.verified, n=2)
        self.lapor(self.verified, status="ditindaklanjuti")
        url = reverse("partner_ui:partner-ignore-reports", args=[self.verified.pk])
        res = self.client.post(url)
        detail = reverse("partner_ui:managed-partner-detail", args=[self.verified.pk])
        self.assertRedirects(res, detail, fetch_redirect_response=False)
        statuses = sorted(PartnerReport.objects.filter(partner=self.verified).values_list("status", flat=True))
        self.assertEqual(statuses, ["diabaikan", "diabaikan", "ditindaklanjuti"])
        self.assertContains(self.client.get(detail), "2 laporan diabaikan.")

    def test_kirim_ulang_email_penangguhan(self):
        res = self.client.post(reverse("partner_ui:partner-resend-email", args=[self.suspended.pk]))
        self.assertRedirects(res, self.detail_url, fetch_redirect_response=False)
        self.assertEqual(mail.outbox[-1].to, [self.suspended.email_usaha])
        self.assertIn("/banding/?token=", mail.outbox[-1].body)
        self.assertContains(self.client.get(self.detail_url), "Email penangguhan dikirim ulang.")

        res = self.client.post(reverse("partner_ui:partner-resend-email", args=[self.verified.pk]))
        detail = reverse("partner_ui:managed-partner-detail", args=[self.verified.pk])
        self.assertContains(self.client.get(detail), "Status partner tidak sesuai untuk aksi ini.")

    def test_aksi_baru_butuh_hak_akses(self):
        appeal = self.banding()
        cases = (
            ("appeal-reject", appeal.pk, "partner.partnership.manage"),
            ("partner-ignore-reports", self.verified.pk, "partner.partnership.manage"),
            ("partner-resend-email", self.suspended.pk, "partner.vendor.suspend"),
        )
        for name, pk, slug in cases:
            with self.subTest(name):
                self.set_slugs(*[item for item in ALL_SLUGS if item != slug])
                res = self.client.post(reverse(f"partner_ui:{name}", args=[pk]), {"alasan": ALASAN})
                self.assertContains(res, MSG_FORBIDDEN, status_code=403)
        appeal.refresh_from_db()
        self.assertEqual(appeal.status, "menunggu")
