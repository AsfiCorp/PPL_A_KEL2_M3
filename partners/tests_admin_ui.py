from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Partner, PartnerStatusLog


class PartnerAdminUITestCase(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_user(
            username="partner-admin",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.admin)
        self.pending = self.make_partner("pending", "Toko Menunggu")
        self.verified = self.make_partner(
            "verified",
            "Toko Aktif",
            status=Partner.StatusPendaftaran.TERVERIFIKASI,
        )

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
        }
        data.update(extra)
        return Partner.objects.create(**data)

    def test_staff_only_for_admin_pages(self):
        self.client.logout()
        url = reverse("partner_ui:admin-dashboard")

        response = self.client.get(url)

        self.assertRedirects(
            response,
            f"{reverse('partner_ui:admin-login')}?next={url}",
        )

    def test_staff_can_sign_in_with_email_to_branded_admin_login(self):
        self.admin.email = "admin@example.test"
        self.admin.save(update_fields=["email"])
        self.client.logout()

        page = self.client.get(reverse("partner_ui:admin-login"))
        response = self.client.post(
            reverse("partner_ui:admin-login"),
            {"username": "admin@example.test", "password": "test-password"},
        )

        self.assertContains(page, "Portal administrator")
        self.assertRedirects(response, reverse("partner_ui:admin-dashboard"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_non_staff_account_cannot_sign_in_to_admin(self):
        user = get_user_model().objects.create_user(
            username="partner-user",
            email="partner@example.test",
            password="test-password",
        )
        self.client.logout()

        response = self.client.post(
            reverse("partner_ui:admin-login"),
            {"username": user.email, "password": "test-password"},
        )

        self.assertContains(response, "Akun ini tidak memiliki akses administrator.")
        self.assertNotIn("_auth_user_id", self.client.session)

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
        self.assertEqual(log.admin_id, self.admin.pk)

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

        activated = self.client.post(
            reverse("partner_ui:partner-reactivate", args=[self.verified.pk])
        )
        self.assertRedirects(activated, reverse("partner_ui:partner-management-list"))
        self.verified.refresh_from_db()
        self.assertEqual(self.verified.status, Partner.StatusPendaftaran.TERVERIFIKASI)
        self.assertIsNone(self.verified.alasan_penangguhan)

    def test_partner_profile_can_be_edited_by_admin(self):
        response = self.client.post(
            reverse("partner_ui:partner-edit", args=[self.verified.pk]),
            {
                "nama_usaha": "Toko Aktif Diperbarui",
                "kategori_usaha": "Jasa",
                "deskripsi_usaha": "Layanan lokal berkualitas.",
                "alamat_usaha": "Jl. Baru No. 2",
                "nomor_telepon_usaha": "081234567890",
                "email_usaha": self.verified.email_usaha,
                "penanggung_jawab_nama": "Pemilik Baru",
                "penanggung_jawab_nik": "3273010101010001",
                "tempat_lahir": "Bandung",
                "tanggal_lahir": "",
            },
        )

        self.assertRedirects(response, reverse("partner_ui:partner-management-list"))
        self.verified.refresh_from_db()
        self.assertEqual(self.verified.nama_usaha, "Toko Aktif Diperbarui")
        self.assertEqual(self.verified.kategori_usaha, Partner.KategoriUsaha.JASA)
