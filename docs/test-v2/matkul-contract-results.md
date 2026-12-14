# Hasil Uji Kontrak `services/matkul` (V2)

Dokumen ini merangkum hasil pengujian kontrak layanan `matkul` melalui NGINX gateway (`http://127.0.0.1:8080/api/matkul-recommender/*`) menggunakan LLM nyata (`gpt-6-luna`), mengacu pada [RULES.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/RULES.md) dan catatan alur pada [matkul-flow-notes.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/matkul-flow-notes.md).

## 1. Metadata Pengujian

- **Commit Hash**: `d4a75507a458e03dead881e24e321cdbb07601e8`
- **Waktu Mulai**: `2026-12-14T09:56:22+07:00`
- **Waktu Selesai**: `2026-12-14T09:57:41+07:00`
- **Model LLM**: `gpt-6-luna` (`judul`, `matkul`, `microcred`)
- **Versi Image Kontainer**: `matkul` = `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`), `nginx` = `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`), `auth-verifier` = `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`) — lengkapnya di [run-meta.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/matkul-contract/run-meta.json).
- **Ekstraksi Panduan (`POST /api/matkul-recommender/panduan/extract-upload`)**:
  - Berkas: `docs/khs-panduan/Panduan Key-in Ganjil 26-27.docx (1).pdf` (`278.494` byte, 7 halaman)
  - Status HTTP: `200`, latensi `1.591,49 milidetik`, hasil ekstraksi `15.133` karakter.
- **Data Mentah & Skrip**:
  - Fixture terurai: [profiles-parsed.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/fixtures/profiles-parsed.json)
  - Runner & summarizer: [matkul_contract_run.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/harness/matkul_contract_run.py), [matkul_contract_summarize.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/harness/matkul_contract_summarize.py)
  - Data mentah per percobaan (`trial-khs_fiktif_sem4_campuran-r01.json` s.d. `r05.json`), [trials.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/matkul-contract/trials.csv), [summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/matkul-contract/summary.json)

## 2. Profil KHS & Pengelompokan Kategori (Langkah 1)

Aturan kategorisasi eksplisit:
- **`campuran`**: memuat nilai `D`/`D+`/`C/D` dan `E`/`F` sekaligus, atau memadukan $\ge 3$ nilai A-band (`A`, `A-`, `A/B`) dengan nilai `D`/`E`/`F`.
- **`ada nilai E`**: memuat `E`/`F` tanpa D-band dan tidak memenuhi aturan `campuran`.
- **`ada nilai D`**: memuat `D`/`D+`/`C/D` tanpa `E`/`F` dan tidak memenuhi aturan `campuran`.
- **`banyak nilai C`**: tanpa `D`/`E`/`F`, proporsi nilai C-band (`B/C`, `C+`, `C`, `C-`) $\ge 30\%$.
- **`kuat`**: tanpa `D`/`E`/`F`, C-band $< 20\%$, A-band $\ge 60\%$.
- **`rata-rata`**: tanpa `D`/`E`/`F` dan tidak masuk kategori `kuat` maupun `banyak nilai C`.

Hasil pemetaan berkas di `docs/khs-panduan/`:
- **`campuran`** (1 berkas): `khs_fiktif_sem4_campuran` (`KHS Fiktif Semester 4 (1).pdf`, `40.598` byte, 1 halaman, 20 MK, 80 SKS, IPK `2,98`; memuat `SIF203` nilai `D` dan `SIF402` nilai `E` bersama 11 nilai A-band).
- **Kategori tanpa berkas (0 berkas)**: `kuat`, `rata-rata`, `ada nilai D`, `ada nilai E`, `banyak nilai C`. Sesuai instruksi, tidak dibuat profil baru.

## 3. Data per Percobaan (`khs_fiktif_sem4_campuran`, $N = 5$)

Seluruh percobaan dikirim melalui `POST /api/matkul-recommender/rekomendasi` dengan JWT student, ukuran body request `17.796` byte, jeda `2,0` detik antar percobaan. `token_usage` tidak dikembalikan oleh endpoint (`null`).

| Ulangan | HTTP | Latensi (milidetik) | Body (byte) | Skema Valid | Recs Total (`ulang`/`baru`) | Rekom Kosong | Inv (a) Full Lulus | Inv (a) Strict Lulus | Inv (a) Baru | Inv (b) Baru | Inv (c) | Inv (d) | Semua Inv | Error |
|---:|---:|---:|---:|---|---:|---|---|---|---|---|---|---|---|---|
| 1 | 200 | 15.150,27 | 17.796 | True | 2 (`2`/`0`) | False | True | False | True | True | True | True | True | - |
| 2 | 200 | 12.261,95 | 17.796 | True | 2 (`2`/`0`) | False | True | False | True | True | True | True | True | - |
| 3 | 200 | 13.925,72 | 17.796 | True | 2 (`2`/`0`) | False | True | False | True | True | True | True | True | - |
| 4 | 200 | 14.004,22 | 17.796 | True | 2 (`2`/`0`) | False | True | False | True | True | True | True | True | - |
| 5 | 200 | 12.308,67 | 17.796 | True | 8 (`2`/`6`) | False | True | False | True | True | True | True | True | - |

Catatan invarian:
- `getStatusLulus` disalin persis dari [uii-grade.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/src/lib/uii-grade.ts#L35-L43) karena `tsx`/`ts-node` tidak dipanggil dari harness Python.
- **Invarian (e) dilewati**: `Panduan Key-in Ganjil 26-27.docx (1).pdf` hanya memuat nama mata kuliah dan SKS tanpa kode mata kuliah (`SIF*`/`UNI*`/`FTI*`), sehingga daftar kode tidak dapat diekstrak dari teks panduan.
- **Perbedaan `Inv (a) Full Lulus` vs `Inv (a) Strict Lulus`**: pada input terdapat `SIF203` bernilai `D` (`getStatusLulus("D") = "Lulus (bersyarat)"`). Secara desain di [route.ts](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/services/matkul/app/api/rekomendasi/route.ts#L127), semua MK dengan `status_lulus !== "Lulus"` (termasuk `D`) dimasukkan ke `repeatRekom` (`jenis: "ulang"`). Oleh karena itu `Inv (a) Strict Lulus` (`startsWith("Lulus")`) bernilai `False` pada 5/5 ulangan karena `SIF203` muncul sebagai `jenis: "ulang"`, sedangkan `Inv (a) Full Lulus` (`status_lulus === "Lulus"`) dan `Inv (a) Baru` (`jenis: "baru"`) bernilai `True` pada 5/5 ulangan.

## 4. Analisis per Profil & Agregat (Langkah 4)

Karena hanya terdapat 1 profil (`khs_fiktif_sem4_campuran`), metrik per profil identik dengan agregat ($N = 5$).

### 4.1 Proporsi & Pemisahan Jaminan Deterministik vs Perilaku LLM

| Metrik / Invarian | Sumber Jaminan (Kode vs LLM/Input) | $k/n$ | Proporsi | Wilson 95% CI |
|---|---|---:|---:|---:|
| HTTP `200` | Infrastruktur + LLM | 5/5 | 100,00% | [56,55%, 100,00%] |
| Skema valid | **Bergantung LLM** + normalisasi `route.ts` | 5/5 | 100,00% | [56,55%, 100,00%] |
| Rekomendasi total kosong (`n_recommendations == 0`) | **Dijamin input/kode** jika ada MK `repeatRows` (2 MK pada profil ini) | 0/5 | 0,00% | [0,00%, 43,45%] |
| Rekomendasi `baru` kosong (`n_baru == 0`) | **Bergantung LLM** + filter kode kosong di `route.ts` | 4/5 | 80,00% | [37,55%, 96,38%] |
| Invarian (a) tidak ada `Lulus` penuh di seluruh rekom | **Dijamin filter deterministik** `route.ts#L262-L265` | 5/5 | 100,00% | [56,55%, 100,00%] |
| Invarian (a) tidak ada `Lulus*` (termasuk `D`) di `baru` | **Dijamin filter deterministik** `route.ts#L262-L265` | 5/5 | 100,00% | [56,55%, 100,00%] |
| Invarian (b) tidak ada MK ulang di `baru` | **Dijamin filter deterministik** `route.ts#L262-L265` | 5/5 | 100,00% | [56,55%, 100,00%] |
| Invarian (c) tidak ada `kode` kosong | **Dijamin filter deterministik** `route.ts#L263-L264` | 5/5 | 100,00% | [56,55%, 100,00%] |
| Invarian (d) `status_lulus` di `evaluasi_nilai` = `getStatusLulus` | **Dijamin kode deterministik** `route.ts#L111, L223-L231` | 5/5 | 100,00% | [56,55%, 100,00%] |
| Semua invarian terpenuhi (`a` full, `a` baru, `b`, `c`, `d`) | Gabungan filter deterministik + struktur output | 5/5 | 100,00% | [56,55%, 100,00%] |

**Temuan penting perilaku LLM vs filter**:
- Invarian (a)–(d) bernilai `5/5` terutama karena `route.ts` membentuk `evaluasi_nilai` dan `repeatRekom` secara deterministik dari input serta menyaring `newRekom` (`k && !passedKodes.has(k) && !repeatKodes.has(k)`), sehingga invarian tersebut menguji filter backend dan bukan kepatuhan murni LLM.
- Pada ulangan 1–4, `n_baru = 0` (`empty_new_recommendations = 4/5`) karena panduan akademik tidak mencantumkan kode MK.
- Pada ulangan 5, LLM tetap lolos filter `kode` non-kosong dengan mengisi `kode: "Tidak tercantum dalam data/panduan"` pada 6 mata kuliah `jenis: "baru"`. Ini menunjukkan filter backend hanya memeriksa ketidak-kosongan string `kode`, bukan validitas format kode MK.

### 4.2 Latensi & Kestabilan Jaccard (`khs_fiktif_sem4_campuran`, $N = 5$)

- **Latensi HTTP `200`**:
  - Median (`p50`): `13.925,72 milidetik` (CI 95% non-parametrik tidak tertutup karena $n = 5$).
  - `p95`: `14.921,06 milidetik` (batas bawah CI 95%: `14.004,22 milidetik`, batas atas terbuka).
- **Kestabilan Jaccard berpasangan** (10 pasangan dari 5 ulangan):
  - Seluruh `rekomendasi_semester_depan`: rata-rata **`0,8667`** (min `0,6667`, maks `1,0000`) — didorong oleh 2 kode `ulang` (`SIF203`, `SIF402`) yang deterministik.
  - Hanya `jenis == "baru"`: rata-rata **`0,6000`** (min `0,0000`, maks `1,0000`) — 6 pasangan `(r1..r4)` identik kosong (`1,0`), sedangkan 4 pasangan dengan `r5` bernilai `0,0`.
