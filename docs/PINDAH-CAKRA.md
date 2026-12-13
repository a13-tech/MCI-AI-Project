# Memindahkan MCI Cakra ke server sendiri (dan mencoba Supabase)

Disiapkan 14 Desember 2026. Saat ini Cakra memakai server dan database yang sama dengan situs MCI, tetapi sudah punya alamat sendiri: `cakra.mci-ai.my.id`. Dokumen ini hanya memuat nama variabel, tanpa nilai atau kunci.

## 1. Kondisi sekarang

| Hal | Keadaan |
| --- | --- |
| Server | Satu layanan Render (`main.py`, Flask). Situs MCI dan Cakra ada di satu proses. |
| Database | Neon Postgres, satu database untuk semuanya. Kode juga jalan di sqlite bila `DATABASE_URL` kosong. |
| Alamat Cakra | `cakra.mci-ai.my.id`. Hook `cakra_host_rute` di `main.py` hanya aktif bila host sama dengan `CAKRA_HOST`. |
| Alamat lama | `mci-ai.my.id/cakra` tetap bekerja. |

Di alamat Cakra hanya jalur ini yang dilayani: `/`, `/cakra`, `/cakra/*`, `/api/cakra/*`, `/api/bug`, `/api/catur*`, `/api/panduan/*`, `/v1/*`, `/aset/*`, `/favicon.ico`, `/robots.txt`. Jalur lain dialihkan (302) ke `MCI_UTAMA_URL`.

## 2. Yang harus kamu lakukan sendiri untuk menyalakan subdomain

Saya tidak menyentuh domain, DNS, atau variabel lingkungan.

1. Render, layanan MCI, Settings, Custom Domains: tambahkan `cakra.mci-ai.my.id`.
2. Di DNS domain, tambahkan CNAME `cakra` ke alamat yang ditunjukkan Render. Tunggu sertifikat HTTPS aktif.
3. Opsional: set `CAKRA_COOKIE_DOMAIN=.mci-ai.my.id` supaya login Cakra berlaku di kedua alamat. Tanpa ini, login di satu alamat tidak terbawa ke alamat lainnya.
4. Opsional: set `CAKRA_HOST` bila alamatnya berbeda, dan `MCI_UTAMA_URL` bila situs utama berpindah.
5. Tambahkan `https://cakra.mci-ai.my.id/` ke Search Console bila ingin tampil di Google.

Keterbatasan yang perlu kamu tahu: masuk otomatis untuk anggota HQ hanya bekerja di `mci-ai.my.id/cakra`. Di subdomain, anggota masuk dengan akun Cakra biasa, kecuali cookie dibagikan lewat langkah 3.

## 3. Isi database yang terkait Cakra

Tabel `cakra_*` (semuanya dibuat otomatis oleh `_ck_tabel()`): `cakra_akun`, `cakra_api_kunci`, `cakra_bagi`, `cakra_folder`, `cakra_kanvas`, `cakra_kuota`, `cakra_laporan`, `cakra_log`, `cakra_mcp`, `cakra_memori`, `cakra_obrolan`, `cakra_otp`, `cakra_paket`, `cakra_personal`, `cakra_proyek`, `cakra_proyek_file`, `cakra_select_daftar`, `cakra_sesi`, `cakra_tim`, `cakra_tim_anggota`, `cakra_tim_kode`.

Tabel non-Cakra yang dipakai halaman Cakra: papan catur (`/api/catur*`), laporan bug (`/api/bug`), dan panduan Wokwi (`/api/panduan/<id>/wokwi`). Bila Cakra dipisah, tiga hal ini ikut dipindah atau dimatikan.

## 4. Variabel lingkungan yang dipakai Cakra (nama saja)

Wajib: `DATABASE_URL`, `SECRET_KEY`.
Mesin AI: variabel kunci dan model untuk tiap penyedia (lihat daftar `*_API_KEY`, `*_MODEL`, `GEMINI_*`, `GROQ_*`, `MISTRAL_*`, `CEREBRAS_MODEL`, `OPENROUTER_MODEL`, `HYDROGEN_MODEL` di `main.py`).
Email: `MAIL_WEBHOOK`, `MAIL_SECRET`, `CAKRA_CS_EMAIL`.
Penyimpanan berkas: `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`.
Alamat: `SITE_URL`, `CAKRA_HOST`, `MCI_UTAMA_URL`, `CAKRA_COOKIE_DOMAIN`.
Lainnya: `MCP_SERVERS`, `KUOTA_*`, `IMG_DAILY_LIMIT`.

## 5. Ketergantungan Cakra pada HQ (yang harus dipotong saat dipisah)

| Ketergantungan | Fungsi di kode | Cara memutus |
| --- | --- | --- |
| Peran dan anggota HQ | `role()`, `is_admin()`, `MEMBERS`, `mid_of()` | Ganti dengan satu akun admin di `cakra_akun`. CEO dikenali lewat daftar email. |
| Masuk otomatis anggota HQ | `_ck_konteks()` (kunci `m:<id>`) | Hapus cabang anggota. Anggota lama dibuatkan akun Cakra. |
| Bendera rilis | `SET[...]` lewat `set_save()` | Pindahkan ke tabel `cakra_pengaturan` atau env. |
| Berkas statis | `web/cakra*.html`, `/aset/*` | Salin bersama folder `web/` yang relevan. |
| Catur, bug, Wokwi | endpoint HQ | Salin fungsinya atau matikan tombolnya. |

## 6. Langkah pindah ke layanan Render terpisah

1. Buat repo atau cabang baru berisi `main.py` yang sudah dipangkas (hanya blok Cakra), `web/cakra*.html`, `/aset`, `requirements.txt`.
2. Buat layanan web baru di Render, set env dari bagian 4.
3. Tahap pertama pakai `DATABASE_URL` yang sama dengan sekarang, jadi data tidak perlu dipindah.
4. Tambahkan `cakra.mci-ai.my.id` ke layanan baru, lalu hapus dari layanan lama.
5. Di layanan lama, biarkan hook `cakra_host_rute` tetap ada: `/cakra` akan mengalihkan ke alamat baru bila kamu menambah satu baris redirect.
6. Uji: daftar, masuk, tanya, unggah berkas, Adu Model, API `/v1`.

## 7. Mencoba Supabase

Supabase itu Postgres, jadi Flask cukup mengganti `DATABASE_URL`. Kode Cakra tidak memakai fitur khusus Neon.

1. Buat proyek Supabase, ambil connection string yang memakai pooler (mode transaksi) dan SSL.
2. Jalankan `main.py` sekali terhadap database kosong: `_ck_tabel()` membuat semua tabel.
3. Salin data bila perlu: `pg_dump` hanya tabel `cakra_*`, lalu `psql` ke Supabase.
4. Arahkan `DATABASE_URL` layanan Cakra ke Supabase. Uji dulu di layanan percobaan, jangan langsung di produksi.
5. Catatan paket gratis: proyek dijeda setelah sekitar 1 minggu tanpa aktivitas, dan batas basis data sekitar 500 MB. Untuk produksi, paket berbayar mulai sekitar 25 dolar per bulan.
6. Auth dan Storage Supabase tidak dipakai Flask saat ini. Bila ingin masuk dengan Google, lebih sederhana memakai OAuth Google langsung di Flask. Kunci OAuth dibuat dan disimpan oleh kamu sendiri.

## 8. Yang tidak berubah

Seri mesin tetap tampil sebagai Cipher, Vertex, dan Genesis. Nama penyedia asli tidak pernah dikirim ke pengguna.
