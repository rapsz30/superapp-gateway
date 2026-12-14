# Laporan Uji Kontrak Matkul V2 — Tanpa Panduan Berkode (`matkul-contract-v2`)

Dokumen ini merangkum hasil pengujian lanjutan layanan `matkul` menggunakan **Panduan Key-in Ganjil 26-27** yang tidak mencantumkan kode mata kuliah pada tabelnya, sesuai protokol [RULES.md](./RULES.md).

---

## 1. Metadata Pengujian

| Atribut | Uji V2 Sintetis (`N = 25`) | Uji V1 `campuran` Digabung (`N = 30` total) |
|---|---|---|
| Commit hash (`git rev-parse HEAD`) | `b0ccd415c1443c21e504c1ac28e958838c0f1713` | `d4a75507a458e03dead881e24e321cdbb07601e8` |
| Tanggal dan jam tercatat (`recorded_at`) | `2026-12-14T14:25:49+07:00` | `2026-12-14T09:55:53+07:00` |
| Model LLM (`matkul` / `judul` / `microcred`) | `gpt-6-luna` | `gpt-6-luna` |
| Image `matkul` | `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`) | `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`) |
| Image `nginx` | `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`) | `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`) |
| Image `auth-verifier` | `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`) | `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`) |
| Image lain (`db`, `redis`, `pocketbase`, `judul-api`, `microcred-api`, `microcred-worker`) | Identik pada `run-meta.json` | Identik pada `run-meta.json` |
| Berkas data mentah & ringkasan | [matkul-contract-v2/](../../gateway/tests/v2/matkul-contract-v2/) | [matkul-contract/](../../gateway/tests/v2/matkul-contract/) |

---

## 2. Profil Input Sintetis & Protokol Eksekusi

Lima profil KHS sintetis dibuat dalam format JSON sesuai skema request `POST /api/matkul-recommender/rekomendasi` di [matkul-synthetic-profiles.json](../../gateway/tests/v2/fixtures/matkul-synthetic-profiles.json), menggunakan tepat **20 mata kuliah realistis** (total **80 SKS**) dari `docs/khs-panduan/KHS Fiktif Semester 4 (1).pdf` dan bobot UII pada `services/matkul/src/lib/uii-grade.ts`:

| ID Profil | Kategori | Total MK | Total SKS | IPK | Komposisi Nilai | Ukuran Body Request |
|---|---|---:|---:|---:|---|---:|
| `khs_sintetis_sem4_kuat` | `kuat` | 20 | 80 | 3,69 | 16 A-band, 4 B+/B, 0 C/D/E/F | 17.740 byte |
| `khs_sintetis_sem4_rata_rata` | `rata-rata` | 20 | 80 | 3,00 | 4 A-band, 13 B-band, 3 C-band (15%), 0 D/E/F | 17.746 byte |
| `khs_sintetis_sem4_ada_d` | `ada nilai D` | 20 | 80 | 2,58 | 2 A-band (< 3), 11 B-band, 5 C-band, 2 D-band (`SIF203=D`, `SIF402=D+`), 0 E/F | 17.744 byte |
| `khs_sintetis_sem4_ada_e` | `ada nilai E` | 20 | 80 | 2,45 | 2 A-band (< 3), 11 B-band, 5 C-band, 0 D-band, 2 E (`SIF203=E`, `SIF402=E`) | 17.743 byte |
| `khs_sintetis_sem4_banyak_c` | `banyak nilai C` | 20 | 80 | 2,52 | 2 A-band, 9 B-band, 9 C-band (45%), 0 D/E/F | 17.747 byte |
| `khs_fiktif_sem4_campuran` *(V1)* | `campuran` | 20 | 80 | 2,98 | Campuran A-band (>= 3), B/C, serta `SIF203=D` dan `SIF402=E` | 17.796 byte |

**Protokol eksekusi ([run_matkul_v2.py](../../gateway/tests/v2/matkul-contract-v2/run_matkul_v2.py))**:
1. Autentikasi akun mahasiswa lewat gateway (`/api/micro-cred/auth/register` dan `/login`).
2. Ekstraksi satu kali berkas `docs/khs-panduan/Panduan Key-in Ganjil 26-27.docx (1).pdf` (`278.494 byte`) melalui `POST /api/matkul-recommender/panduan/extract-upload`: **HTTP 200**, latensi **1.770,38 milidetik**, menghasilkan **15.133 karakter** `panduan_text`.
3. Pengiriman berurutan **5 profil × 5 ulangan = 25 permintaan** ke `POST /api/matkul-recommender/rekomendasi` dengan jeda **2,0 detik** antar permintaan, lalu digabungkan perhitungannya dengan **5 ulangan `campuran`** sebelumnya lewat [summarize_matkul_v2.py](../../gateway/tests/v2/matkul-contract-v2/summarize_matkul_v2.py) menjadi total **N = 30 percobaan**.

---

## 3. Ringkasan Hasil Agregat (`N = 30` Gabungan & `N = 25` Sintetis)

> [!IMPORTANT]
> **Pemisahan Invarian Filter vs. LLM**: Pada `services/matkul/app/api/rekomendasi/route.ts`, backend menyaring `rekomendasi_semester_depan` secara deterministik menurut **`kode`** (`k && !passedKodes.has(k) && !repeatKodes.has(k)`) serta menimpa `evaluasi_nilai` dengan `getStatusLulus` (`uii-grade.ts`). Oleh karena itu, invarian **(a)–(d)** menguji efektivitas filter/kode aplikasi, sedangkan **(a')** (berbasis `nama`, yang tidak disaring ulang oleh backend terutama saat `kode` berupa placeholder) dan **(e')** (keterlacakan nama ke tabel Panduan) mengukur perilaku **LLM**.

### 3.1 Metrik Keandalan, Kekosongan Rekomendasi, dan Kode Placeholder

| Metrik | Gabungan `N = 30` (`k/N`) | Persentase (Wilson 95% CI) | Sintetis Baru `N = 25` (`k/N`) | Persentase (Wilson 95% CI) |
|---|---:|---|---:|---|
| Respons HTTP 200 | 30/30 | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| Skema respons valid | 30/30 | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| Rekomendasi keseluruhan kosong (`n_total == 0`) | 9/30 | 30,00% (16,66%–47,88%) | 9/25 | 36,00% (20,25%–55,48%) |
| **Rekomendasi `baru` kosong (`n_baru == 0`)** | **18/30** | **60,00% (42,32%–75,41%)** | **14/25** | **56,00% (37,07%–73,33%)** |
| **Percobaan memuat kode placeholder (`baru`)** — seluruh percobaan | **11/30** | **36,67% (21,87%–54,49%)** | **10/25** | **40,00% (23,40%–59,26%)** |
| **Percobaan memuat kode placeholder (`baru`)** — syarat `n_baru > 0` | **11/12** | **91,67% (64,61%–98,51%)** | **10/11** | **90,91% (62,26%–98,38%)** |
| **Item `baru` berkode placeholder** (`item_baru`) | **63/69** | **91,30% (82,30%–95,95%)** | **57/63** | **90,48% (80,74%–95,56%)** |
| Item total (`ulang + baru`) berkode placeholder | 63/99 | 63,64% (53,82%–72,44%) | 57/83 | 68,67% (58,06%–77,64%) |

### 3.2 Invarian Kontrak (Terpisah: Jaminan Filter vs. Perilaku LLM)

| Kategori | Invarian | Gabungan `N = 30` (`k/N`) | Persentase (Wilson 95% CI) | Sintetis `N = 25` (`k/N`) | Persentase (Wilson 95% CI) |
|---|---|---:|---|---:|---|
| **Dijamin Filter Kode** | **(a)** Tidak ada `kode` lulus pada rekomendasi `baru` | 30/30 | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| **Dijamin Filter Kode** | **(b)** Tidak ada `kode` daftar ulang pada rekomendasi `baru` | 30/30 | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| **Dijamin Filter Kode** | **(c)** Tidak ada `kode` string kosong (`""`) | 30/30 | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| **Dijamin Logika Deterministik** | **(d)** `evaluasi_nilai` cocok dengan `getStatusLulus` (`uii-grade.ts`) | 30/30 | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| **Bergantung pada LLM** | **(a')** Tidak ada `nama` rekomendasi `baru` yang sama dengan MK lulus di KHS | 30/30 *(12/12 saat `n_baru > 0`)* | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| **Bergantung pada LLM** | **(e')** Nama rekomendasi `baru` ada pada daftar mata kuliah tabel panduan | 30/30 *(12/12 saat `n_baru > 0`)* | 100,00% (88,65%–100,00%) | 25/25 | 100,00% (86,68%–100,00%) |
| **Bergantung pada LLM** | **(e') tingkat item `baru`** (item `baru` ada di tabel panduan) | 69/69 | 100,00% (94,73%–100,00%) | 63/63 | 100,00% (94,25%–100,00%) |
| *(Catatan cakupan)* | **(e')** seluruh item (`ulang + baru`) ada di tabel panduan Ganjil | 15/30 | 50,00% (33,15%–66,85%) | 15/25 | 60,00% (40,74%–76,60%) |

> [!NOTE]
> Mengapa **(e') seluruh item (`ulang + baru`)** bernilai `15/30` (`50,00%`)? Pada profil `campuran`, `ada nilai D`, dan `ada nilai E` (`15` percobaan), sistem memunculkan `SIF203` (*Algoritme dan Struktur Data*) dan `SIF402` (*Sistem Cerdas dan Pendukung Keputusan*) sebagai rekomendasi `jenis: "ulang"`. Keduanya adalah mata kuliah semester genap (Semester 2 dan 4 pada KHS fiktif) yang memang tidak tercantum dalam *Panduan Key-in Semester Ganjil*. Sementara itu, seluruh **69/69** item rekomendasi `jenis: "baru"` cocok persis dengan mata kuliah Semester 5 pada tabel Panduan Ganjil.

### 3.3 Latensi Agregat

| Kelompok | N | p25 (milidetik) | Median / p50 (milidetik) | p75 (milidetik) | IQR (milidetik) | p95 (milidetik) | Rentang Min–Maks (milidetik) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gabungan V1 + V2 | 30 | 9.263,69 | 10.788,74 *(95% CI: 9.507,25–11.926,92)* | 12.216,68 | 2.952,99 | 13.968,89 | 8.026,68–15.150,27 |
| Sintetis V2 saja | 25 | 9.235,66 | 10.158,29 *(95% CI: 9.239,06–11.493,23)* | 11.518,56 | 2.282,90 | 13.236,87 | 8.026,68–13.389,31 |

---

## 4. Hasil Per Profil (`6` Profil × `5` Ulangan = `30`)

Semua 30 percobaan memperoleh `HTTP 200`, `schema_valid = True`, serta lulus 5/5 pada seluruh invarian filter **(a)–(d)**, **(a')**, dan **(e') pada `baru`**.

| Profil (`category`, IPK) | Rek. `baru` Kosong (`k/5`, Wilson 95% CI) | Placeholder `baru` / Total (`k/5`) | Placeholder `baru` saat `n_baru > 0` | Item Placeholder `baru` | **(a')** (`k/5`) | **(e') `baru`** (`k/5`) | **(e') semua** (`k/5`) | Jaccard Semua Item | Jaccard Nama `baru` | p50 / p95 Latensi (milidetik) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `khs_fiktif_sem4_campuran` (`campuran`, IPK 2,98) | 4/5 = 80,00% (37,55%–96,38%) | 1/5 = 20,00% | 1/1 = 100,00% | 6/6 | 5/5 | 5/5 | 0/5 | 0,7000 | 0,6000 | 13.925,72 / 14.921,06 |
| `khs_sintetis_sem4_kuat` (`kuat`, IPK 3,69) | 2/5 = 40,00% (11,76%–76,93%) | 3/5 = 60,00% | 3/3 = 100,00% | 18/18 | 5/5 | 5/5 | 5/5 | 0,4000 | 0,4000 | 12.080,88 / 13.263,77 |
| `khs_sintetis_sem4_rata_rata` (`rata-rata`, IPK 3,00) | 3/5 = 60,00% (23,07%–88,24%) | 2/5 = 40,00% | 2/2 = 100,00% | 9/9 | 5/5 | 5/5 | 5/5 | 0,3500 | 0,3500 | 9.235,66 / 9.555,10 |
| `khs_sintetis_sem4_ada_d` (`ada nilai D`, IPK 2,58) | 3/5 = 60,00% (23,07%–88,24%) | 1/5 = 20,00% | 1/2 = 50,00% | 6/12 | 5/5 | 5/5 | 0/5 | 0,4643 | 0,4000 | 10.934,28 / 11.732,52 |
| `khs_sintetis_sem4_ada_e` (`ada nilai E`, IPK 2,45) | 2/5 = 40,00% (11,76%–76,93%) | 3/5 = 60,00% | 3/3 = 100,00% | 18/18 | 5/5 | 5/5 | 0/5 | 0,5500 | 0,4000 | 11.518,56 / 12.997,57 |
| `khs_sintetis_sem4_banyak_c` (`banyak nilai C`, IPK 2,52) | 4/5 = 80,00% (37,55%–96,38%) | 1/5 = 20,00% | 1/1 = 100,00% | 6/6 | 5/5 | 5/5 | 5/5 | 0,6000 | 0,6000 | 9.337,60 / 10.085,83 |

*(Pada profil tanpa nilai D/E yaitu `kuat`, `rata-rata`, dan `banyak nilai C`, setiap kali `n_baru == 0` maka seluruh daftar `rekomendasi_semester_depan` menjadi kosong: berturut-turut 2/5, 3/5, dan 4/5 percobaan.)*

---

## 5. Temuan Perilaku Kode Placeholder vs. Kode Halusinasi

Dari seluruh 12 percobaan yang menghasilkan rekomendasi `baru` (total **69 item `baru`**, seluruhnya memilih dari 6 mata kuliah Paket/Mandiri Semester 5 pada Tabel 6 & Tabel 7):
1. **11 dari 12 percobaan (`91,67%`) menggunakan kode placeholder** dengan **9 variasi string yang berbeda-beda**:
   - `"Tidak tercantum dalam data/panduan"` (`campuran` r05 — 6 item)
   - `"Tidak tercantum"` (`ada_d` r05, `rata_rata` r01 — 12 item)
   - `"Kode tidak tercantum dalam panduan"` (`ada_e` r01 — 6 item)
   - `"—"` (`ada_e` r02 — 6 item)
   - `"Kode tidak dicantumkan dalam panduan"` (`ada_e` r05 — 6 item)
   - `"Kode tidak dicantumkan"` (`banyak_c` r03 — 6 item)
   - `"Tidak dicantumkan dalam panduan"` (`kuat` r01, `rata_rata` r02 — 9 item)
   - `"KODE_TIDAK_DICANTUMKAN"` (`kuat` r02 — 6 item)
   - `"N/A"` (`kuat` r03 — 6 item)
2. **1 dari 12 percobaan (`8,33%`) menghasilkan kode fiktif/halusinasi**:
   - Pada `khs_sintetis_sem4_ada_d` ulangan ke-3 (`r03`, lihat [trial-khs_sintetis_sem4_ada_d-r03.json](../../gateway/tests/v2/matkul-contract-v2/trial-khs_sintetis_sem4_ada_d-r03.json)), model `gpt-6-luna` mengarang kode berurutan (`SIF405`, `SIF406`, `SIF407`, `UNI607`, `UNI608`, `UNI609`) melanjutkan kode terakhir pada KHS input (`SIF404`, `UNI606`), meskipun kode tersebut tidak tercantum di Panduan.
3. Karena filter backend pada `route.ts` hanya mencocokkan `kode` terhadap `passedKodes` dan `repeatKodes`, pemakaian string placeholder yang tidak seragam (seperti `"—"` atau `"N/A"`) maupun kode karangan (`SIF405..UNI609`) tetap lolos dari filter kode backend tanpa terdeteksi sebagai duplikat maupun kode tidak sah.

---

## 6. Log Kontainer `matkul` (Jumlah Item Pra-Penyaringan)

Pemeriksaan log kontainer `docker compose logs --tail 200 matkul` setelah seluruh 25 percobaan selesai hanya menampilkan log startup Next.js (`▲ Next.js 16.0.10`, `Ready in 2.5s`) dan tidak memuat catatan jumlah item rekomendasi sebelum penyaringan (`newRaw.length`) per permintaan. Hal ini konsisten dengan kode `services/matkul/app/api/rekomendasi/route.ts` yang hanya mencetak log bila terjadi kegagalan parsing JSON.

- **Jumlah item sebelum penyaringan di log `matkul`: `tidak tersedia`**.
- **Dampak interpretasi**: Untuk 18 percobaan dengan `n_baru == 0` (`60,00%`), tidak dapat dipastikan dari log apakah model memang mengembalikan array kosong untuk item `baru` atau mengisi `kode: ""` sehingga dibuang oleh filter `!kode` di backend.

---

## 7. Lampiran: Daftar Mata Kuliah dari Tabel Panduan Key-in Ganjil 26-27 (`panduan-courses.json`)

Daftar berikut diekstrak dari `docs/khs-panduan/Panduan Key-in Ganjil 26-27.docx (1).pdf` (Tabel 1, 2, 3, 4, 6, 7, 8, 10, 11, 12, serta Poin 10 halaman 6; Tabel 5 dan Tabel 9 berisi ringkasan SKS/ketentuan). Salinan terstruktur tersedia di [panduan-courses.json](../../gateway/tests/v2/matkul-contract-v2/panduan-courses.json). Seluruh nama pada tabel panduan ini tidak memiliki kolom kode mata kuliah.

| No | Sumber Tabel | Kelompok | Nama Mata Kuliah pada Panduan | SKS | Alias / Variasi Penulisan yang Diterima untuk `(e')` |
|---:|---|---|---|---:|---|
| 1 | Tabel 1 | Paket Semester 1 | Pendidikan Agama Islam | 2 | — |
| 2 | Tabel 1 | Paket Semester 1 | Pendidikan Pancasila | 2 | — |
| 3 | Tabel 1 | Paket Semester 1 | Pemikiran Desain | 4 | — |
| 4 | Tabel 1 | Paket Semester 1 | Fundamen Matematika | 6 | — |
| 5 | Tabel 1 | Paket Semester 1 | Fundamen Informatika | 3 | — |
| 6 | Tabel 1 | Paket Semester 1 | Logika Pemrograman | 3 | — |
| 7 | Tabel 2 | Paket Semester 3 | Sistem dan Jaringan Komputer (SJK) | 6 | Sistem dan Jaringan Komputer; SJK |
| 8 | Tabel 2 | Paket Semester 3 | Pengembangan Aplikasi Berbasis Web (PABW) | 6 | Pengembangan Aplikasi Berbasis Web; PABW |
| 9 | Tabel 2 | Paket Semester 3 | Manajemen Pengembangan TI (MPTI) | 6 | Manajemen Pengembangan TI; Manajemen Pengembangan Teknologi Informasi; MPTI |
| 10 | Tabel 3 | MKWU Semester 3 | Pendidikan Kewarganegaraan | 2 | — |
| 11 | Tabel 4 | Tambahan Semester 3 | Fundamen Sains Data (FSD) | 4 | Fundamen Sains Data; FSD |
| 12 | Tabel 6 | Paket Semester 5 | Pengembangan Aplikasi Bergerak | 4 | — *(direkomendasikan 11 kali)* |
| 13 | Tabel 6 | Paket Semester 5 | Pengembangan Aplikasi Informatika Medis | 4 | — *(direkomendasikan 11 kali)* |
| 14 | Tabel 6 | Paket Semester 5 | Pengembangan Gim | 4 | — *(direkomendasikan 11 kali)* |
| 15 | Tabel 7 | Key-in Mandiri Semester 5 | Islam Ulil Albab | 3 | Islam UA *(direkomendasikan 12 kali)* |
| 16 | Tabel 7 | Key-in Mandiri Semester 5 | Bahasa Arab Al-Qur’an | 2 | Bahasa Arab Al-Qur'an; Bahasa Arab Al Quran *(direkomendasikan 12 kali)* |
| 17 | Tabel 7 | Key-in Mandiri Semester 5 | Bahasa Indonesia untuk Komunikasi Ilmiah | 3 | Bahasa Indonesia Komunikasi Ilmiah; BIKI *(direkomendasikan 12 kali)* |
| 18 | Tabel 8 | Tambahan Semester 5 | Islam Rahmatan lil 'Alamin | 3 | Islam Rahmatan lil ’Alamin; Islam Rahmatan lil Alamin; Islam RLA |
| 19 | Tabel 8 | Tambahan Semester 5 | MK Pilihan *(slot generik)* | 3 | Mata Kuliah Pilihan |
| 20 | Tabel 10 | Mata Kuliah Pilihan | Arsitektur Perangkat Lunak | 3 | — |
| 21 | Tabel 10 | Mata Kuliah Pilihan | Big Data | 3 | — |
| 22 | Tabel 10 | Mata Kuliah Pilihan | Deep Learning | 3 | — |
| 23 | Tabel 10 | Mata Kuliah Pilihan | Forensika Digital | 3 | — |
| 24 | Tabel 10 | Mata Kuliah Pilihan | Gim Serius | 3 | — |
| 25 | Tabel 10 | Mata Kuliah Pilihan | Intelijen Bisnis | 3 | — |
| 26 | Tabel 10 | Mata Kuliah Pilihan | Internet of Things | 3 | IoT |
| 27 | Tabel 10 | Mata Kuliah Pilihan | Keamanan Siber dan Informasi | 3 | — |
| 28 | Tabel 10 | Mata Kuliah Pilihan | Manajemen Teknologi Informasi | 3 | — |
| 29 | Tabel 10 | Mata Kuliah Pilihan | Teknologi Blockchain | 3 | — |
| 30 | Tabel 11 | Penjaluran Awal — Skripsi | Metodologi Penelitian | 3 | — |
| 31 | Tabel 11 | Penjaluran Awal — Skripsi | Kajian Pustaka | 3 | — |
| 32 | Tabel 11 | Penjaluran Awal — Skripsi | Penelitian | 4 | — |
| 33 | Tabel 11 | Penjaluran Awal — Pengabdian | Metode Pengabdian Masyarakat | 3 | — |
| 34 | Tabel 11 | Penjaluran Awal — Pengabdian | Kajian Situasi | 3 | — |
| 35 | Tabel 11 | Penjaluran Awal — Pengabdian | Pengabdian Masyarakat | 4 | — |
| 36 | Tabel 11 | Penjaluran Awal — Kewirausahaan | Metode Perintisan Bisnis | 3 | — |
| 37 | Tabel 11 | Penjaluran Awal — Kewirausahaan | Kajian Peluang Bisnis | 3 | — |
| 38 | Tabel 11 | Penjaluran Awal — Kewirausahaan | Perintisan Bisnis | 4 | — |
| 39 | Tabel 11 | Penjaluran Awal — Magang | Manajemen Diri | 3 | — |
| 40 | Tabel 11 | Penjaluran Awal — Magang | Magang | 4 | — |
| 41 | Tabel 11 | Penjaluran Awal — Magang | Diseminasi Hasil Magang | 3 | — |
| 42 | Tabel 12 | Penjaluran Akhir | Tugas Akhir | 8 | — |
| 43 | Tabel 12 | Penjaluran Akhir | Karya Ilmiah | 5 | — |
| 44 | Poin 10 (hal. 6) | Ketentuan Tambahan | Kuliah Kerja Nyata | 2 | KKN |
