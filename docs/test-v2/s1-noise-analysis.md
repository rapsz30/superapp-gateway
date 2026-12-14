# Analisis Noise dan Kondisi Eksekusi S1 (`smoke-s1`)

## Metadata

- **Commit Hash (`git rev-parse HEAD`)**: `d4a75507a458e03dead881e24e321cdbb07601e8` (`d4a7550`, branch `main`)
- **Waktu Analisis**: `2026-12-12T16:12:00+07:00`
- **Waktu Pengambilan Data S1**: `2026-12-12T15:54:03+07:00` s.d. `2026-12-12T16:00:43+07:00`
- **Model LLM Terkonfigurasi**: `judul=gpt-6-luna; matkul=gpt-6-luna; microcred=gpt-6-luna` (`llm_called: false` pada seluruh run S1)
- **Versi Image (Docker `29.8.0`)**: lihat rincian di [s1-summary-medians.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/s1-summary-medians.json) (`nginx:1.27-alpine` `sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10`, `postgres:15.5` `sha256:15b7f8dd3b75bc8f86ba8e875e92e560c03fd6314fe0a4d1315e169421aace01`, `redis:7.2` `sha256:0637954999d01b7c9ce9167db2da50656e2590d3b884f1c600c5f63bb6e6773c`, `grafana/k6:latest` `sha256:3e4186aea62e11a45560bfc51e19eeafe82fc07ce069c78aff44b7ff893d9a5e`, serta image build `superapp-*` pada `d4a7550`).
- **Cakupan Tugas**: Hanya membaca data di [gateway/tests/v2/smoke-s1/](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/) dan skrip V1/V2; tidak menjalankan sistem.

---

## 1. Tabel Metrik per Run, Kondisi Host Pra-Run, dan CPU Rata-rata Container

Seluruh metrik latensi/request berasal dari berkas mentah k6 (`s1*-r*.json`), kondisi host pra-run dari [host-conditions.csv](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/host-conditions.csv) / [host-conditions.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/host-conditions.json), dan CPU rata-rata tiap container dihitung dari baris `stats-s1*.csv` yang berada pada jendela `[protocol.started_at, protocol.ended_at]` tiap repetisi.

### 1a. Metrik Request dan Kondisi Host Sebelum Tiap Run

| Run | Warm-up (detik) | p50 (milidetik) | p95 (milidetik) | p99 (milidetik) | Reqs | Error Rate (%) | Dropped | CPU_idle Pra-Run (%) | FreeMem Pra-Run (mebibyte) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s1a-healthz-100rps-r1` | 10 | 0,49 | 0,65 | 1,35 | 3.001 | 0,00% | 0 | 14,50 | 500,9 |
| `s1a-healthz-100rps-r2` | 0 | 0,48 | 0,64 | 1,04 | 3.000 | 0,00% | 0 | 48,29 | 783,2 |
| `s1a-healthz-100rps-r3` | 0 | 0,48 | 0,75 | 1,00 | 3.001 | 0,00% | 0 | 30,76 | 698,0 |
| `s1b-gw-tracks-100rps-r1` | 10 | 8,65 | 93,95 | 511,28 | 2.993 | 0,00% | 7 | 17,65 | 749,6 |
| `s1b-gw-tracks-100rps-r2` | 0 | 10,01 | 554,49 | 770,76 | 2.977 | 0,00% | 24 | 43,13 | 759,2 |
| `s1b-gw-tracks-100rps-r3` | 0 | 11,24 | 435,87 | 518,52 | 2.996 | 0,00% | 5 | 87,55 | 828,3 |
| `s1c-direct-tracks-100rps-r1` | 10 | 5,77 | 97,54 | 749,84 | 2.981 | 0,00% | 20 | 32,74 | 808,6 |
| `s1c-direct-tracks-100rps-r2` | 0 | 8,31 | 828,44 | 1.383,42 | 2.958 | 0,00% | 43 | 75,46 | 841,7 |
| `s1c-direct-tracks-100rps-r3` | 0 | 5,89 | 247,15 | 685,81 | 2.983 | 0,00% | 17 | 52,87 | 768,4 |

### 1b. CPU Rata-rata Tiap Container per Run (`stats-s1*.csv`)

Nilai di bawah adalah rata-rata aritmetika `cpu_perc` dari `N` sampel `docker stats --no-stream` yang jatuh dalam jendela `[started_at, ended_at]` tiap run (`100%` setara 1 core logis penuh).

| Run | Sampel (`N`) | `nginx` (%) | `auth-verifier` (%) | `microcred-api` (%) | `db` (%) | `redis` (%) | `microcred-worker` (%) | `judul-api` (%) | `matkul` (%) | `pocketbase` (%) | `k6` (%) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `s1a-healthz-100rps-r1` | 10 | 16,09 | 15,95 | 11,34 | 1,75 | 0,54 | 0,20 | 4,97 | 0,00 | 0,39 | 78,90 |
| `s1a-healthz-100rps-r2` | 7 *(k6: 6)* | 1,92 | 4,36 | 0,81 | 1,05 | 0,62 | 0,16 | 3,08 | 0,00 | 0,46 | 12,61 |
| `s1a-healthz-100rps-r3` | 8 *(k6: 7)* | 2,07 | 0,21 | 3,60 | 0,01 | 0,62 | 0,18 | 0,21 | 2,99 | 1,09 | 13,08 |
| `s1b-gw-tracks-100rps-r1` | 11 *(k6: 10)* | 7,60 | 29,60 | 70,29 | 11,14 | 0,35 | 0,14 | 0,20 | 3,91 | 0,05 | 12,59 |
| `s1b-gw-tracks-100rps-r2` | 8 *(k6: 7)* | 7,89 | 21,20 | 53,95 | 10,11 | 0,20 | 0,16 | 3,48 | 4,71 | 0,02 | 12,30 |
| `s1b-gw-tracks-100rps-r3` | 7 | 9,10 | 32,47 | 67,83 | 11,13 | 0,35 | 0,16 | 6,64 | 0,00 | 0,50 | 14,67 |
| `s1c-direct-tracks-100rps-r1` | 11 *(k6: 10)* | 0,38 | 4,51 | 63,75 | 9,08 | 0,52 | 0,14 | 0,18 | 2,36 | 0,29 | 13,74 |
| `s1c-direct-tracks-100rps-r2` | 8 *(k6: 7)* | 0,51 | 3,45 | 68,22 | 11,81 | 0,75 | 0,17 | 0,65 | 0,01 | 0,06 | 15,72 |
| `s1c-direct-tracks-100rps-r3` | 8 *(k6: 7)* | 0,00 | 7,87 | 49,52 | 6,50 | 0,18 | 0,13 | 0,19 | 2,96 | 0,01 | 12,08 |

---

## 2. Pemeriksaan Mekanisme "Calm" pada `run-perf.ps1` V1 vs `run-smoke-s1.ps1` V2

1. **Pada [run-perf.ps1](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/perf/run-perf.ps1) V1** *(identik antara commit V1 `26a284a` dan `HEAD`)*:
   - **Tidak ada** pemeriksaan "calm" (host tenang maupun container tenang) sebelum tiap run.
   - `run-perf.ps1` hanya memanggil `Test-StackHealthy` sebelum dan sesudah tiap ulangan (memeriksa 9 container aktif dan tidak `unhealthy|starting|Exited|Dead|Restarting`) serta `Start-Sleep -Seconds 2` setelah tiap ulangan (baris 357).
2. **Pada [run-smoke-s1.ps1](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/run-smoke-s1.ps1) V2**:
   - **Tidak mewarisi** pemeriksaan "calm" karena `run-perf.ps1` V1 sendiri memang tidak memilikinya (skrip `run-smoke-s1.ps1` tidak diubah sesuai instruksi).
   - **Perbedaan terhadap `run-perf.ps1` V1**: `run-smoke-s1.ps1` menambahkan fungsi `Get-HostConditionSnapshot` sebelum tiap ulangan untuk **mencatat secara pasif** `cpu_idle_pct`, `free_mem_kb`/`free_mem_mib`, dan 6 proses teratas berdasarkan `WorkingSet64`, namun tetap **langsung menjalankan** k6 tanpa menunggu ambang tenang host maupun container.
3. **Catatan skrip V1 lain (`run-baseline.ps1`)**:
   - Pada commit V1 `26a284a`, pemeriksaan "calm" hanya ada di [run-baseline.ps1](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/baseline/run-baseline.ps1#L211-L249) melalui fungsi `Wait-ContainersCalm` (`MaxWaitSec = 60` detik, `PostCalmSleepSec = 15` detik), yaitu memantau total `CPU%` seluruh container via `docker stats --no-stream` hingga `< 5,0%` pada **2 sampel beruntun** (interval `2 detik`), lalu jeda `15 detik` (dan menandai `calm_before = $false` bila melebihi `60 detik`). Fungsi ini memeriksa **CPU container**, bukan CPU idle atau beban proses non-Docker pada host Windows.

---

## 3. Urutan Jalur dan Jeda Antar Run

- **Urutan jalur**: **Tetap (tidak dirotasi)** pada baik `run-perf.ps1` V1 maupun `run-smoke-s1.ps1` V2:
  1. `s1a-healthz-100rps` (`r1` -> `r2` -> `r3`)
  2. `s1b-gw-tracks-100rps` (`r1` -> `r2` -> `r3`)
  3. `s1c-direct-tracks-100rps` (`r1` -> `r2` -> `r3`)
  *(Rotasi urutan jalur hanya terdapat pada `run-baseline.ps1`, bukan pada `run-perf.ps1` atau `run-smoke-s1.ps1`.)*
- **Jeda antar run**:
  - **Dalam kode**: `Start-Sleep -Seconds 2` setelah tiap ulangan (identik antara `run-perf.ps1` baris 357 dan `run-smoke-s1.ps1` baris 634).
  - **Jeda aktual pada timestamp V2 (`started_at[i] - ended_at[i-1]`)**: berkisar **`6,0` s.d. `8,0` detik** karena tambahan waktu `Get-HostConditionSnapshot` (`Get-Counter -SampleInterval 1 -MaxSamples 2` ~`2 detik` + query CIM/process) serta startup container `grafana/k6`:
    - `s1a r1 -> r2`: `7,0 detik` (`15:54:53` -> `15:55:00`)
    - `s1a r2 -> r3`: `6,0 detik` (`15:55:33` -> `15:55:39`)
    - `s1a r3 -> s1b r1`: `7,0 detik` (`15:56:13` -> `15:56:20`)
    - `s1b r1 -> r2`: `6,0 detik` (`15:57:06` -> `15:57:12`)
    - `s1b r2 -> r3`: `6,0 detik` (`15:57:47` -> `15:57:53`)
    - `s1b r3 -> s1c r1`: `7,0 detik` (`15:58:26` -> `15:58:33`)
    - `s1c r1 -> r2`: `7,0 detik` (`15:59:17` -> `15:59:24`)
    - `s1c r2 -> r3`: `8,0 detik` (`15:59:57` -> `16:00:05`)

---

## 4. Hubungan Data `CPU_idle` Pra-Run dan `p95` (Tanpa Kesimpulan Lolos/Gagal)

Data berpasangan per skenario, diurutkan dari `CPU_idle` terendah ke tertinggi:

| Skenario | Urutan `CPU_idle` | Run | Warm-up (detik) | CPU_idle Pra-Run (%) | p95 (milidetik) |
|---|---|---|---:|---:|---:|
| `s1a-healthz-100rps` | Terendah | `r1` | 10 | 14,50 | 0,65 |
| `s1a-healthz-100rps` | Menengah | `r3` | 0 | 30,76 | 0,75 |
| `s1a-healthz-100rps` | Tertinggi | `r2` | 0 | 48,29 | 0,64 |
| `s1b-gw-tracks-100rps` | Terendah | `r1` | 10 | 17,65 | 93,95 |
| `s1b-gw-tracks-100rps` | Menengah | `r2` | 0 | 43,13 | 554,49 |
| `s1b-gw-tracks-100rps` | Tertinggi | `r3` | 0 | 87,55 | 435,87 |
| `s1c-direct-tracks-100rps` | Terendah | `r1` | 10 | 32,74 | 97,54 |
| `s1c-direct-tracks-100rps` | Menengah | `r3` | 0 | 52,87 | 247,15 |
| `s1c-direct-tracks-100rps` | Tertinggi | `r2` | 0 | 75,46 | 828,44 |

**Observasi faktual dari data di atas**:
- Run dengan `CPU_idle` pra-run terendah pada ketiga skenario (`s1a-r1` `14,50%`, `s1b-r1` `17,65%`, `s1c-r1` `32,74%`) **tidak bertepatan** dengan `p95` tertinggi di masing-masing skenario: pada `s1b` dan `s1c`, nilai `p95` terendah justru terjadi pada `r1` (`93,95 milidetik` dan `97,54 milidetik`), sedangkan `p95` tertinggi terjadi pada `r2` (`554,49 milidetik` dengan `CPU_idle` `43,13%` pada `s1b`, serta `828,44 milidetik` dengan `CPU_idle` `75,46%` pada `s1c`).
- Catatan cakupan data: `CPU_idle` hanya dicatat sebagai satu sampel sesaat **sebelum** run dimulai, bukan sepanjang durasi run (`32–46 detik`), dan `r1` memiliki `warmup_sec=10` sedangkan `r2`/`r3` `warmup_sec=0`.

---

## 5. Proses Non-Docker dengan Penggunaan Memori dan CPU Tertinggi

1. **Keterbatasan pencatatan CPU proses non-Docker**:
   - Selama run berlangsung, `collect-stats-v2.ps1` hanya merekam metrik container via `docker stats --no-stream`.
   - Pada snapshot pra-run ([host-conditions.json](file:///d:/File/Kuliah/Semester%206/Penelitian%20Tugas%20Akhir/SuperApp/superapp-gateway/gateway/tests/v2/smoke-s1/host-conditions.json)), `Get-HostConditionSnapshot` hanya menyimpan **6 proses teratas berdasarkan memori (`WorkingSet64` / `mem_mb`)**, **tanpa** mencatat CPU per proses. Oleh karena itu, proses non-Docker dengan pemakaian **CPU** tertinggi saat run **tidak tercatat** di berkas hasil.
2. **Proses non-Docker dengan pemakaian memori (`WorkingSet64`) terbesar pada snapshot pra-run** *(di luar `vmmemWSL` `474,8–659,2 megabyte` dan `com.docker.backend` `105,2–117,9 megabyte`)*:

| Proses Non-Docker | Kategori | Frekuensi di Top-6 (dari 9 snapshot) | Rentang Memori (`mem_mb`, megabyte) | Catatan Kemunculan |
|---|---|---:|---|---|
| `Memory Compression` | Sistem Windows | 9 / 9 | `212,8 – 526,1 megabyte` | Tertinggi di `s1b-r2` (`526,1 megabyte`) dan `s1a-r1` (`512,9 megabyte`) |
| `Code` | **IDE (Visual Studio Code)** | 14 entri pada 9 / 9 snapshot | `90,0 – 310,7 megabyte` per proses | Sering muncul 2 proses sekaligus di Top-6 (mis. `310,7 + 163,7 = 474,4 megabyte` di `s1a-r2`; `271,0 + 168,1 = 439,1 megabyte` di `s1a-r1`; `272,0 + 154,7 = 426,7 megabyte` di `s1c-r1`; `245,1 + 154,6 = 399,7 megabyte` di `s1b-r1`) |
| `chrome` | Browser (proses residu) | 5 / 9 | `137,8 – 278,1 megabyte` | Muncul di `s1a-r2` (`137,8 megabyte`), `s1a-r3` (`278,1 megabyte`), `s1c-r1` (`160,4 megabyte`), `s1c-r2` (`274,4 megabyte`), `s1c-r3` (`164,8 megabyte`) |
| `WindowsTerminal` | Terminal | 2 / 9 | `152,3 – 248,7 megabyte` | Muncul di `s1a-r1` (`248,7 megabyte`) dan `s1b-r1` (`152,3 megabyte`) |
| `MsMpEng` | Windows Defender | 9 / 9 | `118,6 – 177,7 megabyte` | Aktif di seluruh 9 snapshot |
| `agy` | **IDE / Agen Antigravity** | 2 / 9 | `122,0 – 125,3 megabyte` | Muncul di `s1b-r3` (`122,0 megabyte`) dan `s1c-r3` (`125,3 megabyte`) |
