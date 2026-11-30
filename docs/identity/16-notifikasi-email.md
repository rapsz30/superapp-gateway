# Notifikasi email lewat BPMN

Status 30 November 2026: **aplikasi dan ketiga BPMN sudah di-deploy (Live), pengiriman asesmen micro sudah
dinyalakan. Pengiriman email dari BPMN belum diuji dengan pengajuan sungguhan.**

Berkas di `alurkerja/` tidak memuat form dan listener yang ditambahkan Studio. Sebelum mengunggah ulang,
gabungkan dengan XML yang terpasang agar form tidak hilang.

## Siapa menerima apa

| Proses | Aktivitas BPMN | Kapan | Penerima |
|---|---|---|---|
| `perencanaan-studi-superapp` | `Notif_Tinjau` | rencana siap ditinjau, juga sesudah revisi | dosen PA |
| | `Task_Pengingat` | tugas tinjauan lewat 2 hari | dosen PA |
| | `Task_KirimRencana` | disetujui | mahasiswa |
| `pengajuan-judul-superapp` | `Notif_Tinjau` | judul diajukan atau selesai diperbaiki | pembimbing TA |
| | `Notif_Revisi` | dosen meminta revisi | mahasiswa |
| | `Notif_JudulDisetujui` | disetujui | mahasiswa |
| `asesmen-microcredential-superapp` (baru) | `Notif_Dosen` | asesmen selesai | dosen PA |

Email memuat NIM dan semester atau jalur, **tanpa nama, judul, atau catatan dosen**.

## Cara kerja

- Ekspresinya wajib berbentuk `emailContext.getInstance(execution.getTenantId(), 'default')...setFrom(...)`.
  Tanpa nama `default` dan alamat From, AlurKerja mencari konfigurasi email workspace dan gagal dengan
  "Konfigurasi email 'null' tidak ditemukan" (uji judul 30 November).
- BPMN memanggil bean AlurKerja `emailContext`. Email masuk ke Mailpit, diteruskan ke Brevo dengan pengirim
  `no-reply@studentgateway.id` (`~/alurkerja/config/mailpit-relay.yml` di server).
- Email "tugas dibuka" berjalan di boundary timer `PT0S` yang tidak menghentikan tugasnya. Email persetujuan
  memakai `asyncBefore`, sehingga keputusan dosen sudah tersimpan sebelum email dikirim.
- Gagal kirim menjadi insiden di AlurKerja. Identity tidak menganggapnya galat pengajuan, dan menandai
  pengajuan disetujui walau prosesnya masih tertahan di langkah email. Pertanyaan Analytics yang menghitung
  `state = 'COMPLETED'` baru menghitungnya setelah email terkirim atau insidennya diselesaikan.
- Micro-cred melapor ke `POST /internal/microcred/asesmen`; identity mengantrekan (tabel `asesmen_microcred`)
  dan memulai proses. Bila identity tidak terjangkau saat itu (tiga percobaan), pemberitahuan asesmen itu hilang.

## Urutan deploy

1. **Server:** tambahkan `INTERNAL_TOKEN` ke env Micro-cred, nilainya sama dengan milik identity.
2. **Deploy aplikasi** (`IKUT_BELUM_COMMIT=1 ./deploy/deploy-vps.sh`). Harus lebih dulu dari BPMN, karena BPMN
   baru memakai variabel `email_mahasiswa`.
3. **Studio AlurKerja (Owner):** deploy ke Live tiga berkas di `alurkerja/`. Dua berkas lama menjadi versi 2;
   proses yang sedang berjalan tetap memakai versi lama. Form tugas yang sudah ada harus tetap terpasang;
   periksa sebelum deploy.
4. **Uji satu proses** per jenis dengan akun beralamat email aktif. Periksa log transaksional Brevo.
5. **Server:** isi `ALURKERJA_PROCESS_KEY_MICROCRED=asesmen-microcredential-superapp` di env identity, lalu
   buat ulang `identity-api`.

## Yang perlu diperhatikan

- Penerima harus alamat email yang aktif. Alamat contoh `@studentgateway.id` tidak menerima email.
- Pengingat tugas bawaan AlurKerja (tiap sekitar 2 jam) tetap berjalan, terpisah dari langkah di atas.
- Bila akun mahasiswa tidak punya email, langkah email mahasiswa menjadi insiden.
