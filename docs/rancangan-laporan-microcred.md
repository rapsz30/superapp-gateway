# Rancangan: laporan kaprodi untuk Micro-Credential

Status: **rancangan, belum dikerjakan** (30 November 2026).

## Tujuan

Kaprodi melihat profil kompetensi dan jumlah peserta Micro-Credential di prodinya, sebagai tab keempat di
halaman `/dosen/analitik`. Datanya lewat AlurKerja, sama seperti tab Mata Kuliah dan Judul Tugas Akhir.

## Keadaan sekarang

- Hasil asesmen tersimpan di basis data Micro-cred (`assessments`, `scores`, `recommendations`). Di server ada
  10 asesmen, 8 selesai.
- Micro-cred tidak punya proses AlurKerja dan tidak mengirim apa pun ke kaprodi.
- Micro-cred hanya mengenal pemilik asesmen lewat `owner_id` (id akun identity). Prodi diketahui identity.

## Alur data

```
Asesmen selesai (worker Micro-cred)
  -> POST /internal/microcred/asesmen   (identity, memakai X-Internal-Token)
  -> identity mencari prodi pemilik akun dan menyimpan antrean kirim
  -> identity memulai proses `asesmen-microcredential-superapp` di AlurKerja
  -> pertanyaan Analytics membaca <<asesmen-microcredential-superapp>>
  -> tab "Micro-Credential" di web
```

Alasan lewat identity: kredensial AlurKerja, data prodi, dan pola memulai proses sudah ada di sana.

## Proses AlurKerja

`alurkerja/asesmen-microcredential-superapp.bpmn`: mulai lalu langsung selesai, tanpa tugas manusia. Fungsinya
hanya mencatat satu asesmen.

| Variabel | Tipe | Isi |
|---|---|---|
| `id_asesmen` | String | juga menjadi business key |
| `kode_peserta` | String | hash id akun berkunci rahasia, untuk menghitung peserta unik |
| `prodi` | String | nama prodi, sama formatnya dengan proses lain |
| `jalur` | String | mis. "Data Analyst" |
| `skor_total` | Double | persen 0-100 |
| `skor_teori` | Double | persen |
| `skor_profil` | Double | persen |
| `skor_esai` | Double | persen |
| `tingkat` | String | `rag_traces.readiness.readiness_tier`, mis. `foundation` |
| `hasil_terbatas` | Boolean | `degraded` |
| `kursus` | String (JSON) | `[{"id","judul"}]` lima rekomendasi teratas |
| `tanggal_selesai` | String | ISO 8601 |

Tidak ada nama, NIM, email, maupun jawaban asesmen. Laporan bersifat rekap.

## Perubahan kode

**Micro-cred**
- Setelah tahap akhir (fusion) selesai, kirim ringkasan ke identity. Kegagalan kirim tidak boleh
  menggagalkan hasil mahasiswa; ulangi sampai identity menjawab berhasil.
- Perlu `INTERNAL_TOKEN` di lingkungan `microcred-worker`.
- Perintah sekali jalan untuk mengirim 8 asesmen lama.

**Identity**
- Endpoint internal baru dan tabel antrean (migrasi Alembic), unik per `id_asesmen` agar tidak tercatat dua kali.
- Pengirim latar belakang yang mengulang bila AlurKerja sedang tidak bisa dihubungi (pola
  `domain/akun_alurkerja.py`). Ini perlu karena AlurKerja di server beberapa kali tersendat.
- Hanya akun mahasiswa yang punya prodi yang dicatat.
- Pengaturan baru `ALURKERJA_PROCESS_KEY_MICROCRED` dan `ALURKERJA_DASHBOARD_MICROCRED`; `tab=microcred`
  di `GET /analitik/dashboard`.

**Frontend**
- Satu tab tambahan "Micro-Credential". Komponen kartu yang ada dipakai ulang.

## Pertanyaan Analytics

Semua memakai saringan prodi dengan nilai bawaan `*` (`parameters[].default_value`), kalau tidak kartunya
tersembunyi dari kaprodi. `F` di bawah berarti `({{prodi}} = '*' OR prodi = {{prodi}})`, dan `P` berarti
`<<asesmen-microcredential-superapp>>`. Tulis lengkap saat dibuat di Studio.

1. **Peserta asesmen**
   `SELECT COUNT(DISTINCT kode_peserta) AS "Peserta" FROM P WHERE F`
2. **Asesmen selesai**
   `SELECT COUNT(*) AS "Asesmen selesai" FROM P WHERE F`
3. **Peserta per jalur**
   `SELECT jalur AS "Jalur", COUNT(DISTINCT kode_peserta) AS "Peserta" FROM P WHERE F GROUP BY jalur ORDER BY "Peserta" DESC`
4. **Profil kompetensi per jalur** (rata-rata persen)
   `SELECT jalur AS "Jalur", ROUND(AVG(skor_teori::numeric),1) AS "Teori", ROUND(AVG(skor_profil::numeric),1) AS "Profil", ROUND(AVG(skor_esai::numeric),1) AS "Esai", ROUND(AVG(skor_total::numeric),1) AS "Total" FROM P WHERE F GROUP BY jalur`
5. **Tingkat kesiapan**
   `SELECT tingkat AS "Tingkat", COUNT(*) AS "Jumlah" FROM P WHERE F GROUP BY tingkat ORDER BY "Jumlah" DESC`
6. **Kursus paling sering direkomendasikan**
   `SELECT k->>'judul' AS "Kursus", COUNT(*) AS "Jumlah" FROM P, jsonb_array_elements(kursus::jsonb) AS k WHERE F GROUP BY k->>'judul' ORDER BY "Jumlah" DESC LIMIT 10`

Kartu 2, 4, 5, dan 6 menghitung semua percobaan; kartu 1 dan 3 menghitung peserta unik.

## Tidak termasuk tahap pertama

- **Pendaftar kursus.** Kursus dibuka di situs luar, sehingga pendaftaran tidak diketahui sistem.
- **Asesmen yang belum selesai.** Hanya yang selesai yang dicatat.
- **Profil per mahasiswa.** Laporan hanya rekap; menampilkan nama perlu keputusan tersendiri.
- **Kompetensi per dimensi soal.** Bisa ditambahkan sebagai variabel bila skor per jenis kurang rinci.

## Urutan pengerjaan

1. **Uji kelayakan:** deploy BPMN, jalankan satu proses data uji, pastikan variabelnya muncul di Analytics.
   Proses tanpa tugas manusia belum pernah dipakai di sini, jadi ini harus terbukti sebelum menulis kode.
2. Identity dan Micro-cred, dengan tes.
3. Pertanyaan dan dashboard di Studio (pemilik akun masuk sendiri), lalu Publish.
4. Tab di web, deploy, kirim asesmen lama.

## Perlu dipastikan ke Bu Nur

1. Apakah "jumlah pendaftar" cukup diartikan jumlah mahasiswa yang mengikuti asesmen?
2. Apakah laporan cukup rekap, atau kaprodi perlu melihat profil per mahasiswa?

## Catatan terpisah

Di server, 6 dari 8 hasil asesmen (28-29 November) bertanda `degraded`. **Penyebabnya sudah dipastikan**
(30 November, pencarian diulang tanpa menyimpan): jawaban durasi tersimpan sebagai huruf pilihan (`A`-`D`),
sedangkan `CourseEnricher.match_user_preferences` mengharapkan `short`/`medium`/`long`/`any`, sehingga semua
kursus tertolak dan dipakai daftar cadangan. Jawaban bayar (`A`-`C`) juga tidak pernah dikenali. Dengan huruf
diterjemahkan, keenamnya menghasilkan 5 kursus. Sudah diperbaiki di kode (`domain/preferences.py`),
**belum di-deploy**. Hasil asesmen lama tetap memakai daftar cadangan sampai asesmennya diulang, jadi perhitungkan
itu saat membaca kartu nomor 6.
