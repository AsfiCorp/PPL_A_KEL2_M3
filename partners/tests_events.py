"""Test T24: event M3 ke M5 (outbox, kirim ulang 1/5/30 menit, endpoint jadwal). M5 selalu di-mock."""
import json
import urllib.error
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import events
from .models import PartnerAppeal, PartnerEventOutbox
from .tests_admin import AdminApiTestBase, make_partner

ADMIN = "/api/m3/v1/admin/partners"
RETRY_URL = "/api/m3/v1/internal/events/retry"
M5 = "https://m5.contoh"


def outbox():
    return list(PartnerEventOutbox.objects.order_by("id"))


def make_due(row):
    PartnerEventOutbox.objects.filter(pk=row.pk).update(next_retry_at=timezone.now() - timedelta(seconds=1))


@override_settings(M3_SERVICE_KEY="kunci-uji", M5_BASE_URL=M5)
class AdminActionEventTest(AdminApiTestBase):
    def test_approve_kirim_partner_approved_dengan_user_id_m1(self):
        p = make_partner("a")
        res = self.client.post(f"{ADMIN}/{p.id}/approve")
        self.assertEqual(res.status_code, 200)
        [row] = outbox()
        self.assertEqual((row.event_type, row.target, row.status, row.attempts),
                         ("partner.approved", "M5", "sent", 1))
        envelope = self.event_post.call_args.args[0]
        self.assertEqual(envelope["event_id"], str(row.event_id))
        self.assertEqual(envelope["source_module"], "M3")
        self.assertIsNone(envelope["recipient_role"])
        self.assertTrue(envelope["occurred_at"].endswith("+07:00"))
        self.assertEqual(envelope["payload"], {
            "partner_id": p.id, "user_id": 501, "unit_usaha_id": 1,
            "name": "Toko a", "category": "Produk", "status": "terverifikasi",
        })

    def test_payload_tanpa_data_pribadi(self):
        p = make_partner("a")
        self.client.post(f"{ADMIN}/{p.id}/approve")
        text = json.dumps(self.event_post.call_args.args[0])
        for secret in ("3273010101010001", "a@contoh.com", "Pemilik a", "token"):
            self.assertNotIn(secret, text)

    def test_suspend_kirim_partner_suspended(self):
        p = make_partner("a", status="terverifikasi")
        res = self.client.post(f"{ADMIN}/{p.id}/suspend", {"alasan_penangguhan": "Tidak kirim pesanan."},
                               format="json")
        self.assertEqual(res.status_code, 200)
        [row] = outbox()
        self.assertEqual(row.event_type, "partner.suspended")
        self.assertEqual(row.payload["payload"]["status"], "ditangguhkan")

    def test_activate_kirim_partner_activated(self):
        p = make_partner("a", status="ditangguhkan")
        PartnerAppeal.objects.create(partner=p, isi_banding="Sudah diperbaiki.")
        res = self.client.post(f"{ADMIN}/{p.id}/activate")
        self.assertEqual(res.status_code, 200)
        [row] = outbox()
        self.assertEqual(row.event_type, "partner.activated")
        self.assertEqual(row.payload["payload"]["status"], "terverifikasi")

    def test_reject_dan_aksi_gagal_tanpa_event(self):
        p = make_partner("a")
        self.client.post(f"{ADMIN}/{p.id}/reject", {"alasan_penolakan": "Data kurang."}, format="json")
        q = make_partner("b", status="ditolak")
        self.assertEqual(self.client.post(f"{ADMIN}/{q.id}/approve").status_code, 409)
        self.assertEqual(outbox(), [])
        self.event_post.assert_not_called()

    def test_m5_gagal_tidak_membatalkan_approve(self):
        self.event_post.return_value = "HTTP 500"
        p = make_partner("a")
        before = timezone.now()
        res = self.client.post(f"{ADMIN}/{p.id}/approve")
        self.assertEqual(res.status_code, 200)
        p.refresh_from_db()
        self.assertEqual(p.status, "terverifikasi")
        [row] = outbox()
        self.assertEqual((row.status, row.attempts, row.last_error), ("pending", 1, "HTTP 500"))
        self.assertAlmostEqual((row.next_retry_at - before).total_seconds(), 60, delta=5)

    def test_m5_kembali_hidup_mengirim_event_tertunda(self):
        self.event_post.return_value = "HTTP 503"
        p = make_partner("a")
        self.client.post(f"{ADMIN}/{p.id}/approve")
        [old] = outbox()
        make_due(old)
        self.event_post.return_value = None
        q = make_partner("b", status="terverifikasi")
        self.client.post(f"{ADMIN}/{q.id}/suspend", {"alasan_penangguhan": "Pesanan tidak pernah dikirim."}, format="json")
        statuses = [r.status for r in outbox()]
        self.assertEqual(statuses, ["sent", "sent"])
        sent_ids = [c.args[0]["event_id"] for c in self.event_post.call_args_list]
        self.assertEqual(sent_ids.count(str(old.event_id)), 2)  # dikirim ulang dengan event_id sama


@override_settings(M3_SERVICE_KEY="kunci-uji", M5_BASE_URL=M5)
class RetryScheduleTest(TestCase):
    def setUp(self):
        patcher = mock.patch("partners.events._post", return_value="HTTP 500")
        self.post = patcher.start()
        self.addCleanup(patcher.stop)
        self.partner = make_partner("a", status="terverifikasi")

    def test_jeda_1_5_30_menit_lalu_gagal(self):
        row = events.publish(events.PARTNER_SUSPENDED, self.partner)
        gaps = []
        for _ in range(3):
            row.refresh_from_db()
            gaps.append(round((row.next_retry_at - timezone.now()).total_seconds() / 60))
            make_due(row)
            events.retry_due()
        row.refresh_from_db()
        self.assertEqual(gaps, [1, 5, 30])
        self.assertEqual((row.status, row.attempts, row.next_retry_at), ("failed", 4, None))
        self.assertEqual(events.retry_due(), {"dicoba": 0, "terkirim": 0})
        self.assertEqual(len({c.args[0]["event_id"] for c in self.post.call_args_list}), 1)

    def test_belum_jatuh_tempo_tidak_dikirim_ulang(self):
        events.publish(events.PARTNER_SUSPENDED, self.partner)
        self.assertEqual(events.retry_due(), {"dicoba": 0, "terkirim": 0})
        self.assertEqual(self.post.call_count, 1)

    def test_berhasil_pada_percobaan_ulang(self):
        row = events.publish(events.PARTNER_SUSPENDED, self.partner)
        make_due(row)
        self.post.return_value = None
        self.assertEqual(events.retry_due(), {"dicoba": 1, "terkirim": 1})
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts, row.last_error), ("sent", 2, None))

    def test_baris_basi_tidak_dikirim_dua_kali(self):
        row = events.publish(events.PARTNER_SUSPENDED, self.partner)  # attempts di DB sekarang 1
        stale = PartnerEventOutbox.objects.get(pk=row.pk)
        stale.attempts = 0
        self.assertFalse(events.deliver(stale))
        self.assertEqual(self.post.call_count, 1)

    @override_settings(M3_SERVICE_KEY="")
    def test_kunci_kosong_event_disimpan_dan_dikirim_setelah_diisi(self):
        row = events.publish(events.PARTNER_SUSPENDED, self.partner)
        row.refresh_from_db()
        self.assertEqual((row.status, row.attempts), ("pending", 0))
        self.post.assert_not_called()
        self.post.return_value = None
        with self.settings(M3_SERVICE_KEY="kunci-uji"):
            self.assertEqual(events.retry_due(), {"dicoba": 1, "terkirim": 1})

    def test_outbox_gagal_disimpan_tidak_melempar(self):
        with mock.patch.object(PartnerEventOutbox, "save", side_effect=RuntimeError("db")):
            self.assertIsNone(events.publish(events.PARTNER_SUSPENDED, self.partner))


@override_settings(M3_SERVICE_KEY="kunci-uji", M3_EVENT_SERVICE_KEY="", M5_BASE_URL=M5 + "/")
class PostToM5Test(TestCase):
    def envelope(self):
        return {"event_id": "e1", "event_type": "partner.approved", "payload": {"partner_id": 1}}

    def test_request_ke_m5(self):
        res = mock.MagicMock(status=200)
        res.__enter__.return_value = res
        with mock.patch("urllib.request.urlopen", return_value=res) as urlopen:
            self.assertIsNone(events._post(self.envelope()))
        req = urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://m5.contoh/api/m5/v1/events")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("X-service-key"), "kunci-uji")
        self.assertEqual(req.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(req.data), self.envelope())
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 5)

    @override_settings(M3_EVENT_SERVICE_KEY="kunci-khusus-m5")
    def test_kunci_khusus_m5_diutamakan(self):
        res = mock.MagicMock(status=202)
        res.__enter__.return_value = res
        with mock.patch("urllib.request.urlopen", return_value=res) as urlopen:
            self.assertIsNone(events._post(self.envelope()))
        self.assertEqual(urlopen.call_args.args[0].get_header("X-service-key"), "kunci-khusus-m5")

    @override_settings(M3_EVENT_SERVICE_KEY="", M3_SERVICE_KEY="")
    def test_kedua_kunci_kosong_tidak_dikirim(self):
        self.assertFalse(events._configured())

    @override_settings(M3_EVENT_SERVICE_KEY="kunci-khusus-m5", M3_SERVICE_KEY="")
    def test_cukup_kunci_khusus_m5(self):
        self.assertTrue(events._configured())

    def test_galat_http_dan_jaringan(self):
        err = urllib.error.HTTPError("u", 401, "x", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=err):
            self.assertEqual(events._post(self.envelope()), "HTTP 401")
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            self.assertEqual(events._post(self.envelope()), "M5 tidak bisa dihubungi")
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError()):
            self.assertEqual(events._post(self.envelope()), "M5 tidak bisa dihubungi")


@override_settings(M3_SERVICE_KEY="kunci-uji", M5_BASE_URL=M5, CRON_SECRET="rahasia-jadwal")
class RetryEndpointTest(TestCase):
    def setUp(self):
        patcher = mock.patch("partners.events._post", return_value=None)
        self.post = patcher.start()
        self.addCleanup(patcher.stop)
        self.client = APIClient()

    def test_tanpa_atau_salah_kunci_401(self):
        self.assertEqual(self.client.get(RETRY_URL).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer salah")
        res = self.client.post(RETRY_URL)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHENTICATED")

    @override_settings(CRON_SECRET="")
    def test_cron_secret_kosong_selalu_ditolak(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer ")
        self.assertEqual(self.client.get(RETRY_URL).status_code, 401)

    def test_kunci_benar_mengirim_ulang(self):
        self.post.return_value = "HTTP 500"
        row = events.publish(events.PARTNER_SUSPENDED, make_partner("a", status="terverifikasi"))
        make_due(row)
        self.post.return_value = None
        self.client.credentials(HTTP_AUTHORIZATION="Bearer rahasia-jadwal")
        for method in (self.client.get, self.client.post):
            res = method(RETRY_URL + "/")
            self.assertEqual(res.status_code, 200)
        self.assertEqual(self.client.get(RETRY_URL).json()["data"], {"dicoba": 0, "terkirim": 0})
        row.refresh_from_db()
        self.assertEqual(row.status, "sent")
