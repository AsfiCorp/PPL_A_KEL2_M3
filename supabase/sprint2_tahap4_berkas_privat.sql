-- Sprint 2 tahap 4: berkas identitas partner (KTP, swafoto) hanya untuk admin M3.
--
-- Jalankan SETELAH:
--   1. SUPABASE_SERVICE_ROLE_KEY terisi di Vercel (production), dan
--   2. kode branch fix/berkas-ktp-privat sudah ter-deploy.
-- Upload dan signed URL memakai service role key, yang melewati RLS,
-- jadi bucket tidak butuh policy untuk publik sama sekali.

-- Bucket privat: URL /object/public/... tidak berlaku lagi.
-- (Sudah dijalankan lebih dulu pada 14 Desember 2026 sebagai penanggulangan darurat.)
update storage.buckets set public = false where id = 'partner-documents';

-- Hapus izin publik untuk membaca/mendaftar dan mengunggah berkas.
drop policy if exists "Public Access" on storage.objects;
drop policy if exists "Public Upload" on storage.objects;

-- Cek: hasil harus public = false dan tidak ada policy untuk bucket ini.
select id, public from storage.buckets where id = 'partner-documents';
select policyname from pg_policies where schemaname = 'storage' and tablename = 'objects';
