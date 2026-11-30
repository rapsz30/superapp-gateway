# Analitik per program studi

Kaprodi hanya melihat prodinya sendiri di halaman Analitik superapp. Sakelarnya `ALURKERJA_ANALITIK_PER_PRODI` pada layanan identity, bawaannya `false` (rekap seluruh prodi seperti semula).

## Status

Dinyalakan di server pada 29 November 2026. Ke-16 pertanyaan di Studio sudah memakai `{{prodi}}` dengan nilai bawaan `*`,
termasuk wordcloud (`analitik-wordcloud.sql`). Pertanyaan baru wajib memakai saringan yang sama, kalau tidak kartunya
tidak ditampilkan kepada kaprodi. Mematikan: set sakelar `false` di berkas env, lalu buat ulang kontainer identity-api dan nginx.

## Urutan menyalakan

1. Deploy superapp dengan sakelar masih `false`.
2. Di AlurKerja Studio > Analytics > Questions, ubah setiap pertanyaan di bawah: tempel SQL barunya, lalu pada variabel `prodi` pilih tipe **Text** dan isi **Default filter widget value** dengan `*`. Simpan.
3. Buka tiga dashboard di Studio. Angkanya harus sama seperti sebelumnya.
4. Isi `ALURKERJA_ANALITIK_PER_PRODI=true` di `~/superapp/env/services/identity/.env`, lalu deploy ulang.
5. Masuk sebagai kaprodi dan superadmin, bandingkan angkanya.

Selama sakelar menyala, kartu yang pertanyaannya belum memuat `{{prodi}}` tidak ditampilkan kepada kaprodi.

Nilai `*` berarti semua prodi. Superapp mengirim nilainya dari hak akses akun di server, lewat `parameters[].default_value`.

## Batasan

- Penyaringan memakai **nama** prodi. Mengganti nama prodi memisahkan data lama; nama kembar ditolak (409).
- Instans tanpa variabel `prodi` hanya terhitung pada tampilan semua prodi.
- Hanya berlaku di superapp. Pengguna AlurKerja Studio tetap melihat semua data.
- Belum diuji: tampilan dashboard Studio dengan nilai bawaan `*`.

## SQL baru

### Superapp - Judul menunggu keputusan (pertanyaan 21)

```sql
SELECT COUNT(*) AS "Judul menunggu" FROM <<pengajuan-judul-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'ACTIVE'
```

### Superapp - Mata kuliah paling banyak diulang (pertanyaan 15)

```sql
SELECT kode AS "Kode", COUNT(*) AS "Jumlah diulang" FROM <<perencanaan-studi-superapp>>, jsonb_array_elements_text(mk_ulang::jsonb) AS kode WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND mk_ulang IS NOT NULL AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY kode ORDER BY "Jumlah diulang" DESC
```

### Superapp - Mata kuliah paling banyak masuk rencana (pertanyaan 16)

```sql
SELECT m->>'kode' AS "Kode", m->>'nama' AS "Mata kuliah", COUNT(*) AS "Jumlah rencana" FROM <<perencanaan-studi-superapp>>, jsonb_array_elements(rencana_mk::jsonb) AS m WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND rencana_mk IS NOT NULL AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY m->>'kode', m->>'nama' ORDER BY "Jumlah rencana" DESC, "Kode"
```

### Superapp - Rata-rata SKS rencana disetujui (pertanyaan 13)

```sql
SELECT ROUND(AVG(total_sks::numeric), 1) AS "Rata-rata SKS" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Rata-rata revisi judul disetujui (pertanyaan 22)

```sql
SELECT COALESCE(ROUND(AVG(jumlah_revisi::numeric), 2), 0) AS "Rata-rata revisi" FROM <<pengajuan-judul-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Rencana dan peringatan per prodi (pertanyaan 11)

```sql
SELECT COALESCE(prodi, 'tidak diketahui') AS "Prodi", semester_target AS "Semester", COUNT(*) AS "Jumlah rencana", COUNT(*) FILTER (WHERE ada_peringatan::text IN ('true', 't', '1')) AS "Dengan peringatan" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY prodi, semester_target ORDER BY prodi, semester_target
```

### Superapp - Rencana menunggu keputusan (pertanyaan 23)

```sql
SELECT COUNT(*) AS "Rencana menunggu" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'ACTIVE'
```

### Superapp - Rencana studi per semester (pertanyaan 14)

```sql
SELECT semester_target AS "Semester", COUNT(*) AS "Diajukan", COUNT(*) FILTER (WHERE state = 'COMPLETED' AND keputusan = 'setuju') AS "Disetujui", COUNT(*) FILTER (WHERE state = 'ACTIVE') AS "Masih berjalan" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY semester_target ORDER BY semester_target
```

### Superapp - Revisi, beban SKS, dan durasi (disetujui) (pertanyaan 10)

```sql
SELECT COUNT(*) AS "Rencana disetujui", ROUND(AVG(jumlah_revisi::numeric), 2) AS "Rata-rata revisi", ROUND(AVG(total_sks::numeric), 1) AS "Rata-rata SKS", ROUND((AVG(EXTRACT(EPOCH FROM (updated_at_::timestamptz - created_at_::timestamptz)) / 60))::numeric, 1) AS "Rata-rata durasi (menit)" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Tema judul per prodi (pertanyaan 18)

```sql
SELECT COALESCE(prodi, 'tidak diketahui') AS "Prodi", tema AS "Tema", COUNT(*) AS "Jumlah judul", COUNT(*) FILTER (WHERE state = 'COMPLETED' AND keputusan = 'setuju') AS "Disetujui" FROM <<pengajuan-judul-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') AND tema IS NOT NULL GROUP BY prodi, tema ORDER BY "Prodi", "Jumlah judul" DESC
```

### Superapp - Tema judul terbanyak (pertanyaan 17)

```sql
SELECT tema AS "Tema", COUNT(*) AS "Jumlah judul" FROM <<pengajuan-judul-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') AND tema IS NOT NULL GROUP BY tema ORDER BY "Jumlah judul" DESC, "Tema"
```

### Superapp - Total judul diajukan (pertanyaan 19)

```sql
SELECT COUNT(*) AS "Judul diajukan" FROM <<pengajuan-judul-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED')
```

### Superapp - Total judul disetujui (pertanyaan 20)

```sql
SELECT COUNT(*) AS "Judul disetujui" FROM <<pengajuan-judul-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Total rencana diajukan (pertanyaan 9)

```sql
SELECT COUNT(*) AS "Rencana diajukan" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED')
```

### Superapp - Total rencana disetujui (pertanyaan 12)

```sql
SELECT COUNT(*) AS "Rencana disetujui" FROM <<perencanaan-studi-superapp>> WHERE ({{prodi}} = '*' OR prodi = {{prodi}}) AND state = 'COMPLETED' AND keputusan = 'setuju'
```

## SQL semula (untuk mengembalikan)

### Superapp - Judul menunggu keputusan (pertanyaan 21)

```sql
SELECT COUNT(*) AS "Judul menunggu" FROM <<pengajuan-judul-superapp>> WHERE state = 'ACTIVE'
```

### Superapp - Mata kuliah paling banyak diulang (pertanyaan 15)

```sql
SELECT kode AS "Kode", COUNT(*) AS "Jumlah diulang" FROM <<perencanaan-studi-superapp>>, jsonb_array_elements_text(mk_ulang::jsonb) AS kode WHERE mk_ulang IS NOT NULL AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY kode ORDER BY "Jumlah diulang" DESC
```

### Superapp - Mata kuliah paling banyak masuk rencana (pertanyaan 16)

```sql
SELECT m->>'kode' AS "Kode", m->>'nama' AS "Mata kuliah", COUNT(*) AS "Jumlah rencana" FROM <<perencanaan-studi-superapp>>, jsonb_array_elements(rencana_mk::jsonb) AS m WHERE rencana_mk IS NOT NULL AND state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY m->>'kode', m->>'nama' ORDER BY "Jumlah rencana" DESC, "Kode"
```

### Superapp - Rata-rata SKS rencana disetujui (pertanyaan 13)

```sql
SELECT ROUND(AVG(total_sks::numeric), 1) AS "Rata-rata SKS" FROM <<perencanaan-studi-superapp>> WHERE state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Rata-rata revisi judul disetujui (pertanyaan 22)

```sql
SELECT COALESCE(ROUND(AVG(jumlah_revisi::numeric), 2), 0) AS "Rata-rata revisi" FROM <<pengajuan-judul-superapp>> WHERE state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Rencana dan peringatan per prodi (pertanyaan 11)

```sql
SELECT COALESCE(prodi, 'tidak diketahui') AS "Prodi", semester_target AS "Semester", COUNT(*) AS "Jumlah rencana", COUNT(*) FILTER (WHERE ada_peringatan::text IN ('true', 't', '1')) AS "Dengan peringatan" FROM <<perencanaan-studi-superapp>> WHERE state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY prodi, semester_target ORDER BY prodi, semester_target
```

### Superapp - Rencana menunggu keputusan (pertanyaan 23)

```sql
SELECT COUNT(*) AS "Rencana menunggu" FROM <<perencanaan-studi-superapp>> WHERE state = 'ACTIVE'
```

### Superapp - Rencana studi per semester (pertanyaan 14)

```sql
SELECT semester_target AS "Semester", COUNT(*) AS "Diajukan", COUNT(*) FILTER (WHERE state = 'COMPLETED' AND keputusan = 'setuju') AS "Disetujui", COUNT(*) FILTER (WHERE state = 'ACTIVE') AS "Masih berjalan" FROM <<perencanaan-studi-superapp>> WHERE state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') GROUP BY semester_target ORDER BY semester_target
```

### Superapp - Revisi, beban SKS, dan durasi (disetujui) (pertanyaan 10)

```sql
SELECT COUNT(*) AS "Rencana disetujui", ROUND(AVG(jumlah_revisi::numeric), 2) AS "Rata-rata revisi", ROUND(AVG(total_sks::numeric), 1) AS "Rata-rata SKS", ROUND((AVG(EXTRACT(EPOCH FROM (updated_at_::timestamptz - created_at_::timestamptz)) / 60))::numeric, 1) AS "Rata-rata durasi (menit)" FROM <<perencanaan-studi-superapp>> WHERE state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Tema judul per prodi (pertanyaan 18)

```sql
SELECT COALESCE(prodi, 'tidak diketahui') AS "Prodi", tema AS "Tema", COUNT(*) AS "Jumlah judul", COUNT(*) FILTER (WHERE state = 'COMPLETED' AND keputusan = 'setuju') AS "Disetujui" FROM <<pengajuan-judul-superapp>> WHERE state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') AND tema IS NOT NULL GROUP BY prodi, tema ORDER BY "Prodi", "Jumlah judul" DESC
```

### Superapp - Tema judul terbanyak (pertanyaan 17)

```sql
SELECT tema AS "Tema", COUNT(*) AS "Jumlah judul" FROM <<pengajuan-judul-superapp>> WHERE state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED') AND tema IS NOT NULL GROUP BY tema ORDER BY "Jumlah judul" DESC, "Tema"
```

### Superapp - Total judul diajukan (pertanyaan 19)

```sql
SELECT COUNT(*) AS "Judul diajukan" FROM <<pengajuan-judul-superapp>> WHERE state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED')
```

### Superapp - Total judul disetujui (pertanyaan 20)

```sql
SELECT COUNT(*) AS "Judul disetujui" FROM <<pengajuan-judul-superapp>> WHERE state = 'COMPLETED' AND keputusan = 'setuju'
```

### Superapp - Total rencana diajukan (pertanyaan 9)

```sql
SELECT COUNT(*) AS "Rencana diajukan" FROM <<perencanaan-studi-superapp>> WHERE state NOT IN ('EXTERNALLY_TERMINATED', 'INTERNALLY_TERMINATED')
```

### Superapp - Total rencana disetujui (pertanyaan 12)

```sql
SELECT COUNT(*) AS "Rencana disetujui" FROM <<perencanaan-studi-superapp>> WHERE state = 'COMPLETED' AND keputusan = 'setuju'
```
