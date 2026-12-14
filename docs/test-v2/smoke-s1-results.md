# Hasil Pengujian V2: Clean Stack, Smoke Test Autentikasi, dan S1 Overhead (`smoke-s1`)

## Metadata Eksekusi

- **Commit Hash (`git rev-parse HEAD`)**: `d4a75507a458e03dead881e24e321cdbb07601e8` (`d4a7550`, branch `main`)
- **Waktu Pengujian**: `2026-12-12T15:51:32+07:00` sampai `2026-12-12T16:00:43+07:00`
- **Model LLM Terkonfigurasi**: `judul=gpt-6-luna; matkul=gpt-6-luna; microcred=gpt-6-luna`
  - Pada `smoke-test.ps1` kasus #15 (`POST /api/judul-recommender/get-recommendations`): memanggil LLM nyata (`gpt-6-luna`) dan menerima HTTP `200` (penggunaan token tidak dicatat oleh endpoint `judul` sehingga tidak tersedia di respons).
  - Pada seluruh skenario S1 (`s1a`, `s1b`, `s1c`): tidak ada pemanggilan LLM (`llm_called: false`).
- **Docker Engine**: `29.8.0` (Windows 11, WSL2)
- **Versi Image Container**:
  - `auth-verifier`: `superapp-auth-verifier` (`sha256:7135ee11ad5671593065a7dadca0f68919c1a393ae6fbe86bb70747266d064aa`)
  - `db`: `postgres:15.5` (`sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`)
  - `judul-api`: `superapp-judul-api` (`sha256:5efbc51683accf5e2d5e32b659a565f8f734bcba5d153853cd2ca30f9437dbb1`)
  - `matkul`: `superapp-matkul` (`sha256:8cefca6ff9c8621231f666faab0f7f20637cb5f1c303fad7bb65d8c41b326de7`)
  - `microcred-api`: `superapp-microcred-api` (`sha256:1717b3e3f2d62fa8b86f2bab1b2522dbc98888e8034fd36ed8cbdb952a1e3b76`)
  - `microcred-worker`: `superapp-microcred-worker` (`sha256:ed4a18fea1456518c2d073cbac9dc3c4306994b7c3caf2750b18243224911cd2`)
  - `nginx`: `nginx:1.27-alpine` (`sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`)
  - `pocketbase`: `superapp-pocketbase` (`sha256:e62ff2c5bf89b3fac9718264ef11148dfb7576b8e83b14f68e955c1961f3de32`)
  - `redis`: `redis:7.2` (`sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`)
  - `grafana/k6`: `grafana/k6:latest` (`sha256:3e4186aea62e11a45560bfc51e19eeafe82fc07ce069c78aff44b7ff893d9a5e`)
- **Berkas Data Mentah**: [gateway/tests/v2/smoke-s1/](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/)

---

## 1. Kondisi Stack Bersih (`docker compose down` lalu `up -d --build`)

Sumber mentah: [stack-build-status.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/stack-build-status.json)

- `docker compose down`: selesai dengan exit code `0` (`15:51:32+07:00` – `15:51:38+07:00`, volume persisten dipertahankan tanpa `-v`).
- `docker compose up -d --build`: selesai dengan exit code `0` (`15:51:38+07:00` – `15:52:22+07:00`).
- Seluruh **9 container** berjalan (`all_healthy: true`):
  - **8 container dengan healthcheck** seluruhnya berstatus **`healthy`**: `auth-verifier`, `db`, `judul-api`, `matkul`, `microcred-api`, `nginx`, `pocketbase`, `redis`.
  - **1 container tanpa blok `healthcheck`** di [docker-compose.yml](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docker-compose.yml): `microcred-worker` berstatus **`Up 24 seconds`** (konsisten dengan perilaku V1 pada [smoke-test-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/smoke-test-results.md)).

---

## 2. Hasil `smoke-test.ps1` Lengkap & Perbandingan dengan Paper

Sumber mentah: [smoke-test-raw.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/smoke-test-raw.json), [smoke-test-console.log](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/smoke-test-console.log)

- **Jumlah cek dieksekusi**: **39**
- **Lulus (`PASS`)**: **39**
- **Gagal (`FAIL`)**: **0**
- **Exit code**: `0` (`15:52:48+07:00` – `15:54:01+07:00`)
- **Status stack pasca-smoke**: `post_smoke_ready: true` (setelah `auth-verifier` dihentikan untuk uji fail-closed `503` dan dinyalakan ulang bersama restart `nginx`, seluruh container kembali aktif dan `healthy`).
- **Catatan kasus #15 (`POST /api/judul-recommender/get-recommendations`)**: dengan model baru `gpt-6-luna`, permintaan ber-JWT `student` sah mengembalikan HTTP **`200`**.

### Perbandingan Jumlah Cek dengan Hasil Paper (39 cek)

- Jumlah cek pada eksekusi V2 (**39 cek: 39 PASS / 0 FAIL**) **sama (tidak berbeda)** dengan **39 baris `PASS`** yang tercatat di log konsol eksekusi paper pada [smoke-test-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/smoke-test-results.md#L64-L118).
- Catatan klarifikasi dokumen paper: pada bagian 1 dan tabel bagian 2 [smoke-test-results.md](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/docs/smoke-test-results.md#L57-L58), tertulis "38 kasus uji" karena baris tabel nomor 38 menggabungkan dua cek terpisah pada kelompok 11 (`health publik tetap 200` dan `pulih setelah start verifier + restart nginx`) ke dalam satu baris tabel, sementara keluaran konsol mentah pada dokumen yang sama memuat seluruh 39 baris `PASS`. Skrip [smoke-test.ps1](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/auth/smoke-test.ps1) sendiri tidak berubah sejak commit `537b37c`.

---

## 3. Kondisi Host Sebelum Tiap Run S1 (100 req/detik x 3 Ulangan)

Sumber mentah: [host-conditions.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/host-conditions.csv), [host-conditions.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/host-conditions.json)

Pengukuran dilakukan sebelum tiap run menggunakan `\Processor(_Total)\% Idle Time` dan `Win32_OperatingSystem.FreePhysicalMemory` (total memori fisik host: `7.883,2 mebibyte`). Aplikasi desktop besar (seperti jendela browser utama Chrome ~1,7 gigabyte dan Word) telah ditutup sebelum eksekusi, namun proses latar belakang sistem, IDE (`Code`, `agy`), terminal, `vmmemWSL`, `Memory Compression`, `MsMpEng`, dan proses residu `chrome` (`137,8–278,1 megabyte` pada `s1a r2/r3` dan `s1c r1/r2/r3`) tercatat dalam `top_processes`.

| Skenario | Ulangan | Waktu Catat | Warm-up (detik) | CPU Idle (%) | Memori Bebas (mebibyte) | Memori Bebas (%) | Proses Terbesar Saat Snapshot |
|---|---:|---|---:|---:|---:|---:|---|
| `s1a-healthz-100rps` | 1 | `15:54:03+07:00` | 10 | 14,50 | 500,9 | 6,35% | `Memory Compression`, `vmmemWSL`, `Code`, `WindowsTerminal`, `MsMpEng` |
| `s1a-healthz-100rps` | 2 | `15:54:58+07:00` | 0 | 48,29 | 783,2 | 9,94% | `vmmemWSL`, `Code`, `Memory Compression`, `MsMpEng`, `chrome` (137,8 megabyte) |
| `s1a-healthz-100rps` | 3 | `15:55:37+07:00` | 0 | 30,76 | 698,0 | 8,85% | `vmmemWSL`, `chrome` (278,1 megabyte), `Code`, `Memory Compression`, `MsMpEng` |
| `s1b-gw-tracks-100rps` | 1 | `15:56:17+07:00` | 10 | 17,65 | 749,6 | 9,51% | `vmmemWSL`, `Memory Compression`, `Code`, `MsMpEng`, `WindowsTerminal` |
| `s1b-gw-tracks-100rps` | 2 | `15:57:09+07:00` | 0 | 43,13 | 759,2 | 9,63% | `vmmemWSL`, `Memory Compression`, `Code`, `MsMpEng`, `com.docker.backend` |
| `s1b-gw-tracks-100rps` | 3 | `15:57:51+07:00` | 0 | 87,55 | 828,3 | 10,51% | `vmmemWSL`, `Code`, `Memory Compression`, `MsMpEng`, `agy` |
| `s1c-direct-tracks-100rps` | 1 | `15:58:30+07:00` | 10 | 32,74 | 808,6 | 10,26% | `vmmemWSL`, `Memory Compression`, `Code`, `chrome` (160,4 megabyte), `MsMpEng` |
| `s1c-direct-tracks-100rps` | 2 | `15:59:22+07:00` | 0 | 75,46 | 841,7 | 10,68% | `vmmemWSL`, `Memory Compression`, `chrome` (274,4 megabyte), `Code`, `MsMpEng` |
| `s1c-direct-tracks-100rps` | 3 | `16:00:02+07:00` | 0 | 52,87 | 768,4 | 9,75% | `vmmemWSL`, `Code`, `Memory Compression`, `chrome` (164,8 megabyte), `agy` |

---

## 4. Hasil S1 Per Ulangan & Perbandingan Median `p50` dan `p95` terhadap V1 (`summary-medians.json`)

Sumber mentah V2: `s1*-r*.json`, [s1-summary-medians.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/s1-summary-medians.json), [s1-v1-comparison.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/s1-v1-comparison.json), dan `stats-s1*.csv`.  
Sumber referensi V1: [summary-medians.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/perf/out-backup-20261030/summary-medians.json).

### Data Mentah V2 per Repetisi

| Skenario | Ulangan | Reqs | Throughput (req/detik) | p50 (milidetik) | p95 (milidetik) | p99 (milidetik) | Rata-rata (milidetik) | Error Rate (%) | Dropped Iterations | VUs Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s1a-healthz-100rps` | 1 | 3.001 | 100,03 | 0,49 | 0,65 | 1,35 | 0,54 | 0,00% | 0 | 50 |
| `s1a-healthz-100rps` | 2 | 3.000 | 100,00 | 0,48 | 0,64 | 1,04 | 0,51 | 0,00% | 0 | 50 |
| `s1a-healthz-100rps` | 3 | 3.001 | 100,03 | 0,48 | 0,75 | 1,00 | 0,53 | 0,00% | 0 | 50 |
| `s1b-gw-tracks-100rps` | 1 | 2.993 | 99,77 | 8,65 | 93,95 | 511,28 | 26,83 | 0,00% | 7 | 57 |
| `s1b-gw-tracks-100rps` | 2 | 2.977 | 99,23 | 10,01 | 554,49 | 770,76 | 85,71 | 0,00% | 24 | 74 |
| `s1b-gw-tracks-100rps` | 3 | 2.996 | 99,87 | 11,24 | 435,87 | 518,52 | 94,68 | 0,00% | 5 | 55 |
| `s1c-direct-tracks-100rps` | 1 | 2.981 | 99,37 | 5,77 | 97,54 | 749,84 | 29,09 | 0,00% | 20 | 69 |
| `s1c-direct-tracks-100rps` | 2 | 2.958 | 98,60 | 8,31 | 828,44 | 1.383,42 | 162,26 | 0,00% | 43 | 92 |
| `s1c-direct-tracks-100rps` | 3 | 2.983 | 99,43 | 5,89 | 247,15 | 685,81 | 36,28 | 0,00% | 17 | 67 |

### Perbandingan Median `p50` dan `p95` (V1 vs V2)

| Skenario | Metrik | V1 Median (milidetik) | V1 Rentang Antar Repetisi `[Min–Maks]` (milidetik) | V2 Median (milidetik) | V2 Rentang Antar Repetisi `[Min–Maks]` (milidetik) | Selisih `V2 - V1` (milidetik) |
|---|---|---:|---|---:|---|---:|
| `s1a-healthz-100rps` | `p50` | 0,38 | `[0,38 – 0,39]` *(0,38; 0,38; 0,39)* | 0,48 | `[0,48 – 0,49]` *(0,49; 0,48; 0,48)* | `+0,10` |
| `s1a-healthz-100rps` | `p95` | 0,53 | `[0,51 – 0,57]` *(0,53; 0,51; 0,57)* | 0,65 | `[0,64 – 0,75]` *(0,65; 0,64; 0,75)* | `+0,12` |
| `s1b-gw-tracks-100rps` | `p50` | 7,12 | `[6,58 – 7,85]` *(7,85; 7,12; 6,58)* | 10,01 | `[8,65 – 11,24]` *(8,65; 10,01; 11,24)* | `+2,89` |
| `s1b-gw-tracks-100rps` | `p95` | 50,12 | `[32,67 – 1.357,75]` *(1.357,75; 32,67; 50,12)* | 435,87 | `[93,95 – 554,49]` *(93,95; 554,49; 435,87)* | `+385,75` |
| `s1c-direct-tracks-100rps` | `p50` | 4,72 | `[4,47 – 4,92]` *(4,47; 4,72; 4,92)* | 5,89 | `[5,77 – 8,31]` *(5,77; 8,31; 5,89)* | `+1,17` |
| `s1c-direct-tracks-100rps` | `p95` | 12,25 | `[7,26 – 113,31]` *(12,25; 7,26; 113,31)* | 247,15 | `[97,54 – 828,44]` *(97,54; 828,44; 247,15)* | `+234,90` |

### Selisih Jalur Gateway (`s1b`) minus Direct (`s1c`)

| Metrik | V1 (`s1b - s1c`) (milidetik) | V2 (`s1b - s1c`) (milidetik) | Selisih `V2 - V1` (milidetik) |
|---|---:|---:|---:|
| Median `p50` | `2,40` (`7,12 - 4,72`) | `4,12` (`10,01 - 5,89`) | `+1,72` |
| Median `p95` | `37,87` (`50,12 - 12,25`) | `188,72` (`435,87 - 247,15`) | `+150,85` |

### Puncak Resource Container Selama S1 V2 (`stats-s1*.csv`)

| Skenario | `nginx` (CPU / Memori) | `auth-verifier` (CPU / Memori) | `microcred-api` (CPU / Memori) | `db` (CPU / Memori) |
|---|---|---|---|---|
| `s1a-healthz-100rps` | 70,11% / 8,0 mebibyte | 87,42% / 44,8 mebibyte | 78,37% / 88,6 mebibyte | 10,97% / 27,9 mebibyte |
| `s1b-gw-tracks-100rps` | 12,80% / 9,5 mebibyte | 70,56% / 46,1 mebibyte | 143,15% / 98,9 mebibyte | 21,86% / 49,1 mebibyte |
| `s1c-direct-tracks-100rps` | 4,10% / 8,0 mebibyte | 47,66% / 44,8 mebibyte | 108,00% / 101,8 mebibyte | 21,31% / 54,9 mebibyte |
