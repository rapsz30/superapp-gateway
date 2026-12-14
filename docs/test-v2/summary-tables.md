# Ringkasan Statistik Terpadu Seluruh Pengujian V2

Dokumen ini dihasilkan dari pembacaan langsung **hanya data mentah** per percobaan / per run / per skenario di `gateway/tests/v2/` oleh skrip [analyze_all.py](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/analysis/analyze_all.py), sesuai [RULES.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/RULES.md).

- **Metadata Sumber Data Mentah**:
  - **Commit Hash**: `d4a75507a458e03dead881e24e321cdbb07601e8`
  - **Rentang Waktu Pengujian**: `2026-12-12T15:52:48+07:00` (`smoke-s1`) s.d. `2026-12-14T13:56:23+07:00` (`degraded-flag`)
  - **Model LLM**: `gpt-6-luna` (`judul`, `matkul`, `microcred`; selama `fault-llm` dan `degraded-flag` diarahkan ke `mock-llm`)
  - **Berkas CSV & JSON Mentah Analisis**: [proportions.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/analysis/proportions.csv), [latency_stats.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/analysis/latency_stats.csv), [failures.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/analysis/failures.csv), [outliers.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/analysis/outliers.csv), [analysis-summary.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/analysis/analysis-summary.json).

---

## 1. Tabel Proporsi & Interval Kepercayaan Wilson 95%

*(Baris `http_requests_ok` pada `smoke-s1` / `smoke-s1-clean`, `calm_before_run`, serta interval Wilson pada skenario deterministik `fault-llm` dihilangkan karena bukan percobaan Bernoulli acak yang independen dan identik.)*

| Uji / Suite | Metrik | $k / n$ | Proporsi (%) | Interval Wilson 95% (%) |
|---|---|---:|---:|---:|
| `smoke-s1 (smoke)` | `checks_passed` | 39 / 39 | 100,00% | [91,03%, 100,00%] |
| `judul-contract` | `http_200` | 50 / 50 | 100,00% | [92,87%, 100,00%] |
| `judul-contract` | `schema_valid` | 50 / 50 | 100,00% | [92,87%, 100,00%] |
| `judul-contract` | `exactly_3_titles` | 50 / 50 | 100,00% | [92,87%, 100,00%] |
| `judul-contract` | `has_references` | 50 / 50 | 100,00% | [92,87%, 100,00%] |
| `judul-contract` | `http_5xx` | 0 / 50 | 0,00% | [0,00%, 7,13%] |
| `microcred-contract` | `completed` | 30 / 30 | 100,00% | [88,65%, 100,00%] |
| `microcred-contract` | `recs_5_to_10` | 29 / 30 | 96,67% | [83,33%, 99,41%] |
| `microcred-contract` | `degraded_true` | 27 / 30 | 90,00% | [74,38%, 96,54%] |
| `microcred-contract` | `all_4_headings_present` | 30 / 30 | 100,00% | [88,65%, 100,00%] |
| `matkul-contract` | `http_200` | 5 / 5 | 100,00% | [56,55%, 100,00%] |
| `matkul-contract` | `schema_valid` | 5 / 5 | 100,00% | [56,55%, 100,00%] |
| `matkul-contract` | `empty_recommendations` | 0 / 5 | 0,00% | [0,00%, 43,45%] |
| `matkul-contract` | `empty_new_recommendations` | 4 / 5 | 80,00% | [37,55%, 96,38%] |
| `matkul-contract` | `all_invariants_pass` | 5 / 5 | 100,00% | [56,55%, 100,00%] |
| `matkul-contract` | `inv_a_strict_no_lulus_in_all` | 0 / 5 | 0,00% | [0,00%, 43,45%] |

### Hitungan Kejadian Uji `fault-llm` (6 Skenario Gangguan Berbeda, Tanpa Interval Wilson)

| Uji / Suite | Metrik | Kejadian ($k / n$) | Persentase (%) |
|---|---|---:|---:|
| `fault-llm` | `judul_readable_error` | 6 / 6 | 100,00% |
| `fault-llm` | `matkul_readable_error` | 6 / 6 | 100,00% |
| `fault-llm` | `microcred_degraded_true` | 5 / 6 | 83,33% |
| `fault-llm` | `non_llm_healthz_200` | 6 / 6 | 100,00% |
| `fault-llm` | `non_llm_tracks_200` | 6 / 6 | 100,00% |
| `fault-llm` | `all_3_services_recovered` | 5 / 6 | 83,33% |

---

## 2. Tabel Latensi (Median, Q1, Q3, IQR, p95)

*(Median dan kuantil lintas 6 skenario berbeda pada `fault-llm` dihilangkan karena setiap skenario memiliki mekanisme gagal yang berlainan; latensi per skenario disajikan di [fault-llm-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/fault-llm-results.md).)*

| Uji / Suite | Metrik Latensi | $n$ | Median (milidetik) | Q1 (milidetik) | Q3 (milidetik) | IQR (milidetik) | p95 (milidetik) | Min – Maks (milidetik) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| `smoke-s1 (s1a-healthz)` | `k6_p50` (antar run, `phase:main`) | 3 | 0,476 | 0,476 | 0,481 | 0,005 | 0,485 | 0,476 – 0,486 |
| `smoke-s1 (s1a-healthz)` | `k6_p95` (antar run, `phase:main`) | 3 | 0,646 | 0,645 | 0,697 | 0,052 | 0,738 | 0,644 – 0,748 |
| `smoke-s1 (s1b-gw-tracks)` | `k6_p50` (antar run, `phase:main`) | 3 | 10,010 | 9,328 | 10,623 | 1,295 | 11,113 | 8,647 – 11,236 |
| `smoke-s1 (s1b-gw-tracks)` | `k6_p95` (antar run, `phase:main`) | 3 | 435,870 | 264,908 | 495,180 | 230,271 | 542,627 | 93,946 – 554,489 |
| `smoke-s1 (s1c-direct-tracks)` | `k6_p50` (antar run, `phase:main`) | 3 | 5,890 | 5,831 | 7,100 | 1,269 | 8,068 | 5,771 – 8,310 |
| `smoke-s1 (s1c-direct-tracks)` | `k6_p95` (antar run, `phase:main`) | 3 | 247,149 | 172,344 | 537,794 | 365,450 | 770,310 | 97,539 – 828,439 |
| `smoke-s1-clean (s1a-healthz)` | `k6_p50` (antar run, `phase:main`) | 5 | 0,404 | 0,401 | 0,478 | 0,077 | 0,697 | 0,399 – 0,752 |
| `smoke-s1-clean (s1a-healthz)` | `k6_p95` (antar run, `phase:main`) | 5 | 0,723 | 0,698 | 0,797 | 0,099 | 1,493 | 0,633 – 1,667 |
| `smoke-s1-clean (s1b-gw-tracks)` | `k6_p50` (antar run, `phase:main`) | 5 | 7,494 | 6,812 | 13,435 | 6,623 | 916,759 | 6,560 – 1.142,589 |
| `smoke-s1-clean (s1b-gw-tracks)` | `k6_p95` (antar run, `phase:main`) | 5 | 1.609,576 | 713,524 | 1.737,401 | 1.023,877 | 2.503,649 | 452,606 – 2.695,211 |
| `smoke-s1-clean (s1c-direct-tracks)` | `k6_p50` (antar run, `phase:main`) | 5 | 667,916 | 4,720 | 719,955 | 715,235 | 1.615,070 | 4,690 – 1.838,848 |
| `smoke-s1-clean (s1c-direct-tracks)` | `k6_p95` (antar run, `phase:main`) | 5 | 2.375,184 | 617,341 | 2.522,390 | 1.905,049 | 4.923,434 | 12,041 – 5.523,695 |
| `judul-contract` | `latency_ms` | 50 | 19.289,950 | 17.841,150 | 22.859,275 | 5.018,125 | 26.603,265 | 16.137,700 – 28.754,100 |
| `microcred-contract` | `submit_to_completed` (dalam milidetik) | 30 | 13.397,500 | 12.420,750 | 13.996,750 | 1.576,000 | 19.769,500 | 5.123,000 – 25.438,000 |
| `microcred-contract` | `server_processing_duration_ms` | 30 | 21,000 | 20,000 | 24,750 | 4,750 | 50,450 | 18,000 – 83,000 |
| `matkul-contract` | `latency_ms` | 5 | 13.925,720 | 12.308,670 | 14.004,220 | 1.695,550 | 14.921,060 | 12.261,950 – 15.150,270 |

---

## 3. Daftar Kegagalan & Kategori Penyebab (`failures.csv`)

Total `9` catatan kegagalan/pelanggaran kontrak ditemukan di seluruh data mentah (semuanya dipertahankan):
1. **`microcred-contract` (`1` kasus)**:
   - `trial-c09-good`: `n_recommendations=1` (di luar rentang 5–10 kursus).
2. **`matkul-contract` (`5` kasus)**:
   - `trial-khs_fiktif_sem4_campuran-r01` s.d. `r05`: `inv_a_strict_false` karena mata kuliah `SIF203` bernilai `D` (`getStatusLulus("D") = "Lulus (bersyarat)"`) dimasukkan secara deterministik oleh `route.ts` ke `repeatRekom` (`jenis: "ulang"`).
3. **`fault-llm` (`3` catatan pada skenario `timeout`)**:
   - `microcred_not_degraded (status=submitted)`: asesmen belum selesai dalam batas polling `260 detik`.
   - `judul_root_http_504`: `GET /api/judul-recommender/` ikut timeout karena worker sinkron `judul-api` terblokir (`60.004,54 milidetik`).
   - `incomplete_recovery_within_window`: `judul` belum pulih dalam jendela `45 detik` tepat setelah `timeout` (`HTTP 504` pada `60.072,93 milidetik`).

---

## 4. Daftar Percobaan Ganjil / Outlier (`outliers.csv`, Tidak Dibuang)

Seluruh angka di bawah diverifikasi langsung dari berkas mentah masing-masing uji (`outliers.csv` dan JSON k6/percobaan):

- **`smoke-s1`** (sumber metrik: `http_req_duration{phase:main}` pada berkas mentah `s1*-r*.json`):
  - `s1b-gw-tracks-100rps-r2`: `p95 = 554,489 milidetik` (`> 2x` run minimum `r1 = 93,946 milidetik`)
  - `s1b-gw-tracks-100rps-r3`: `p95 = 435,870 milidetik` (`> 2x` run minimum `r1 = 93,946 milidetik`)
  - `s1c-direct-tracks-100rps-r2`: `p95 = 828,439 milidetik` (`> 2x` run minimum `r1 = 97,539 milidetik`)
  - `s1c-direct-tracks-100rps-r3`: `p95 = 247,149 milidetik` (`> 2x` run minimum `r1 = 97,539 milidetik`)
  - *Klarifikasi selisih `268,12` vs `247,15` milidetik pada `s1c-r3`*: pada berkas mentah [s1c-direct-tracks-100rps-r3.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/s1c-direct-tracks-100rps-r3.json), metrik keseluruhan `http_req_duration` / `http_req_duration{expected_response:true}` memiliki `p(95) = 268,122 milidetik`, sedangkan metrik fase utama `http_req_duration{phase:main}` memiliki `p(95) = 247,149 milidetik` (`247,15 milidetik`, yang dipakai di [smoke-s1-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/smoke-s1-results.md)). Angka `268,122 milidetik` sebelumnya muncul karena versi awal `analyze_all.py` membaca `http_req_duration{expected_response:true}` sebelum diperbaiki ke `http_req_duration{phase:main}`.
- **`smoke-s1-clean`** (sumber metrik: `http_req_duration{phase:main}` pada `smoke-s1-clean/s1*-r*.json`):
  - `s1a-healthz-100rps-r2`: `p95 = 1,667 milidetik` (`> batas atas Tukey 0,946 milidetik`)
  - `s1c-direct-tracks-100rps-r3`: `p95 = 5.523,695 milidetik` (`> batas atas Tukey 5.379,963 milidetik`)
- **`microcred-contract`** (pagar Tukey `submit_to_completed`: `[10.056,75; 16.360,75] milidetik` dari `Q1 = 12.420,75`, `Q3 = 13.996,75`, `IQR = 1.576,00 milidetik`):
  - `trial-c09-good`: `n_recommendations = 1` (`< 5`) dan `submit_to_completed = 21.844,0 milidetik` (`21,844 detik`, di atas batas atas)
  - `trial-c01-good`: `25.438,0 milidetik` (`25,438 detik`, dipicu 2 retry `gpt_request_error`)
  - `trial-c29-good`: `17.234,0 milidetik` (`17,234 detik`)
  - `trial-c03-empty`: `5.338,0 milidetik` (`5,338 detik`)
  - `trial-c07-empty`: `5.123,0 milidetik` (`5,123 detik`)
  - `trial-c11-empty`: `5.358,0 milidetik` (`5,358 detik`)
  - `trial-c15-empty`: `5.893,0 milidetik` (`5,893 detik`)
  - `trial-c19-empty`: `5.578,0 milidetik` (`5,578 detik`)
  - `trial-c23-empty`: `5.359,0 milidetik` (`5,359 detik`)
  - `trial-c27-empty`: `6.544,0 milidetik` (`6,544 detik`) *(seluruh 7 siklus pola `empty` berada di bawah pagar bawah karena esai kosong melewati panggilan LLM)*
- **`matkul-contract`**:
  - `trial-khs_fiktif_sem4_campuran-r05`: `n_baru = 6` dengan `kode: "Tidak tercantum dalam data/panduan"`, sementara `r01`–`r04` menghasilkan `n_baru = 0`.
- **`fault-llm`**:
  - Skenario `timeout`: `microcred` masih berstatus `submitted` pada `261.492,14 milidetik` (`261,49 detik`), dan `judul_root` terkena `HTTP 504` pada `60.004,54 milidetik` (`60,00 detik`).

---

## 5. Hasil Pemeriksaan Silang terhadap `docs/test-v2/*-results.md`

| Laporan | Kecocokan | Catatan Ketidakcocokan / Pembulatan |
|---|---|---|
| [smoke-s1-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/smoke-s1-results.md) | Cocok | Pembulatan 2 desimal pada `s1a-healthz` (`0,48` vs `0,476 milidetik`; `0,65` vs `0,646 milidetik`); angka lainnya (`39/39`, `10,010`, `435,870`, `5,890`, `247,149`) cocok. |
| [judul-contract-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/judul-contract-results.md) | Cocok | Pembulatan 1 desimal pada `p50` (`19.289,9` vs `19.289,950 milidetik`) dan `p95` (`26.603,3` vs `26.603,265 milidetik`). |
| [microcred-contract-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/microcred-contract-results.md) | Cocok | Pembulatan 2 desimal dalam detik pada `p50` (`13,40 detik` vs `13.397,500 milidetik`) dan `p95` (`19,77 detik` vs `19.769,500 milidetik`). |
| [matkul-contract-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/matkul-contract-results.md) | Cocok persis | Tidak ada ketidakcocokan. |
| [fault-llm-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/test-v2/fault-llm-results.md) | Cocok persis | Tidak ada ketidakcocokan. |
| `smoke-s1-clean` | Belum ada `*-results.md` | Angka pada tabel di atas menjadi ringkasan baru langsung dari data mentah `smoke-s1-clean`. |
