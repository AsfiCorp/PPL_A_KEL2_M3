-- Sprint 2 tahap 2: jalankan SETELAH kode T22 + T18 sudah di-deploy ke Vercel.
-- Kode lama masih menulis ke kolom ini, jadi jangan dijalankan sebelum deploy.

begin;

-- 0006: password_hash (PBKDF2) diganti password_encrypted
alter table public.partners drop column if exists password_hash;

-- 0007: kode PRT dihapus (constraint unik dan index ikut terhapus)
alter table public.partners drop column if exists partner_id;

commit;
